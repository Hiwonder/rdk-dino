/* X5 的 VSE 按目标档位向 GstPushSrc 输出一路 NV12。 */
#include <gst/base/gstpushsrc.h>
#include <stdint.h>
#include <sp_vio.h>

#define SD_WIDTH 640
#define SD_HEIGHT 360
#define HD_WIDTH 1280
#define HD_HEIGHT 720
#define Q960_WIDTH 1280
#define Q960_HEIGHT 960
#define SENSOR_4X3_WIDTH 1632
#define SENSOR_4X3_HEIGHT 1232
#define SENSOR_WIDTH 1920
#define SENSOR_HEIGHT 1080
#define SENSOR_FPS 30
#define PACKAGE "wonderduck"
#define FRAME_CAPS "video/x-raw, format=(string)NV12, framerate=(fraction)" G_STRINGIFY(SENSOR_FPS) "/1, "
#define OUTPUT_CAPS(w, h) FRAME_CAPS "width=(int)" G_STRINGIFY(w) ", height=(int)" G_STRINGIFY(h)
#define SD_CAPS OUTPUT_CAPS(SD_WIDTH, SD_HEIGHT)
#define HD_CAPS OUTPUT_CAPS(HD_WIDTH, HD_HEIGHT)
#define Q960_CAPS OUTPUT_CAPS(Q960_WIDTH, Q960_HEIGHT)
#define FHD_CAPS OUTPUT_CAPS(SENSOR_WIDTH, SENSOR_HEIGHT)

typedef struct {
    GstPushSrc parent;
    void *camera;
    guint output_width;
    guint output_height;
} X5Src;
typedef GstPushSrcClass X5SrcClass;
G_DEFINE_TYPE(X5Src, x5_src, GST_TYPE_PUSH_SRC)

static GstStaticPadTemplate output = GST_STATIC_PAD_TEMPLATE(
    "src", GST_PAD_SRC, GST_PAD_ALWAYS, GST_STATIC_CAPS(SD_CAPS "; " HD_CAPS "; " Q960_CAPS "; " FHD_CAPS));

enum { PROP_OUTPUT_WIDTH = 1, PROP_OUTPUT_HEIGHT };

/* 输出档位在构造时指定，以免流运行期间改变尺寸和缓冲区大小。 */
static void x5_set_property(GObject *object, guint property, const GValue *value, GParamSpec *spec) {
    X5Src *src = (X5Src *)object;
    switch (property) {
    case PROP_OUTPUT_WIDTH:
        src->output_width = g_value_get_uint(value);
        break;
    case PROP_OUTPUT_HEIGHT:
        src->output_height = g_value_get_uint(value);
        break;
    default:
        G_OBJECT_WARN_INVALID_PROPERTY_ID(object, property, spec);
    }
}

/* 对外暴露已选尺寸，便于核对源实例的协商结果。 */
static void x5_get_property(GObject *object, guint property, GValue *value, GParamSpec *spec) {
    const X5Src *src = (const X5Src *)object;
    switch (property) {
    case PROP_OUTPUT_WIDTH:
        g_value_set_uint(value, src->output_width);
        break;
    case PROP_OUTPUT_HEIGHT:
        g_value_set_uint(value, src->output_height);
        break;
    default:
        G_OBJECT_WARN_INVALID_PROPERTY_ID(object, property, spec);
    }
}

/* 宽高以档位成对校验，让协商和硬件启动使用同一套约束。 */
static const gchar *x5_output_caps(const X5Src *src) {
    if (src->output_width == SD_WIDTH && src->output_height == SD_HEIGHT)
        return SD_CAPS;
    if (src->output_width == HD_WIDTH && src->output_height == HD_HEIGHT)
        return HD_CAPS;
    if (src->output_width == Q960_WIDTH && src->output_height == Q960_HEIGHT)
        return Q960_CAPS;
    if (src->output_width == SENSOR_WIDTH && src->output_height == SENSOR_HEIGHT)
        return FHD_CAPS;
    return NULL;
}

/* 在相机开启前固定协商结果，避免下游请求与 VSE 实际出图不一致。 */
static GstCaps *x5_get_caps(GstBaseSrc *base, GstCaps *filter) {
    const gchar *description = x5_output_caps((X5Src *)base);
    if (!description)
        return gst_caps_new_empty();
    GstCaps *caps = gst_caps_from_string(description);
    if (filter) {
        GstCaps *selected = gst_caps_intersect_full(filter, caps, GST_CAPS_INTERSECT_FIRST);
        gst_caps_unref(caps);
        return selected;
    }
    return caps;
}

/* 独占相机的时间限定在管线运行期间，停流后归还 CSI 和 VSE。 */
static gboolean x5_stop(GstBaseSrc *base) {
    X5Src *src = (X5Src *)base;
    if (src->camera) {
        sp_vio_close(src->camera);
        sp_release_vio_module(src->camera);
        src->camera = NULL;
    }
    return TRUE;
}

/* 16:9 档位使用 1920x1080 裁剪模式，4:3 960p 使用 1632x1232 2x2 binning 全视场模式。 */
static gboolean x5_start(GstBaseSrc *base) {
    X5Src *src = (X5Src *)base;
    if (!x5_output_caps(src)) {
        GST_ELEMENT_ERROR(src, RESOURCE, SETTINGS,
            ("不支持 %u×%u 的 VSE 输出", src->output_width, src->output_height),
            ("仅支持 640×360、1280×720、1280×960 和 1920×1080"));
        return FALSE;
    }
    const gboolean is_4x3 = (src->output_width == Q960_WIDTH && src->output_height == Q960_HEIGHT);
    sp_sensors_parameters sensor = {
        .raw_height = is_4x3 ? SENSOR_4X3_HEIGHT : SENSOR_HEIGHT,
        .raw_width = is_4x3 ? SENSOR_4X3_WIDTH : SENSOR_WIDTH,
        .fps = SENSOR_FPS,
    };
    int32_t width = (int32_t)src->output_width, height = (int32_t)src->output_height;
    const int32_t channels = (!is_4x3 && width == SENSOR_WIDTH) ? 0 : 1;
    src->camera = sp_init_vio_module();
    if (!src->camera) {
        GST_ELEMENT_ERROR(src, RESOURCE, OPEN_READ, ("无法初始化 X5 VIO"), (NULL));
        return FALSE;
    }
    /* SDK 包装器始终调用 memcpy，0 个额外通道也传有效地址。 */
    int32_t ret = sp_open_camera_v2(src->camera, 0, SP_HOST_AUTO_DETECT, channels,
        &sensor, &width, &height);
    if (ret != 0) {
        GST_ELEMENT_ERROR(src, RESOURCE, OPEN_READ, ("无法打开 CSI 上的 IMX219"), ("ret=%d", ret));
        x5_stop(base);
        return FALSE;
    }
    gst_base_src_set_blocksize(base, FRAME_BUFFER_SIZE(src->output_width, src->output_height));
    return TRUE;
}

/* 让 SDK 按尺寸选定 VSE 通道，直接把该路 NV12 写入下游缓冲区。 */
static GstFlowReturn x5_fill(GstPushSrc *push, GstBuffer *buffer) {
    X5Src *src = (X5Src *)push;
    const int32_t width = (int32_t)src->output_width, height = (int32_t)src->output_height;
    gsize bytes = FRAME_BUFFER_SIZE(width, height);
    GstMapInfo map;
    if (!gst_buffer_map(buffer, &map, GST_MAP_WRITE))
        return GST_FLOW_ERROR;
    int32_t ret = map.size < bytes ? -1 : sp_vio_get_frame(
        src->camera, (char *)map.data, width, height, 500);
    gst_buffer_unmap(buffer, &map);
    if (ret != 0) {
        GST_ELEMENT_ERROR(src, RESOURCE, READ, ("未取得 %d×%d VSE 帧", width, height), ("ret=%d", ret));
        return GST_FLOW_ERROR;
    }
    gst_buffer_resize(buffer, 0, bytes);
    GST_BUFFER_DURATION(buffer) = GST_SECOND / SENSOR_FPS;
    return GST_FLOW_OK;
}

/* 扫描插件时只注册能力和属性，采集设备在管线启动时打开。 */
static void x5_src_class_init(X5SrcClass *klass) {
    GObjectClass *object = G_OBJECT_CLASS(klass);
    object->set_property = x5_set_property;
    object->get_property = x5_get_property;
    GParamFlags flags = G_PARAM_READWRITE | G_PARAM_CONSTRUCT_ONLY | G_PARAM_STATIC_STRINGS;
    g_object_class_install_property(object, PROP_OUTPUT_WIDTH,
        g_param_spec_uint("output-width", "Output width",
            "Width of the 640x360, 1280x720, 1280x960 or 1920x1080 VSE output", 0, G_MAXUINT, SD_WIDTH, flags));
    g_object_class_install_property(object, PROP_OUTPUT_HEIGHT,
        g_param_spec_uint("output-height", "Output height",
            "Height of the 640x360, 1280x720, 1280x960 or 1920x1080 VSE output", 0, G_MAXUINT, SD_HEIGHT, flags));
    GstElementClass *element = GST_ELEMENT_CLASS(klass);
    gst_element_class_set_static_metadata(element, "X5 IMX219", "Source/Video",
        "IMX219 capture with VSE scaling", "WonderDuck");
    gst_element_class_add_static_pad_template(element, &output);
    GST_BASE_SRC_CLASS(klass)->start = x5_start;
    GST_BASE_SRC_CLASS(klass)->stop = x5_stop;
    GST_BASE_SRC_CLASS(klass)->get_caps = x5_get_caps;
    GST_PUSH_SRC_CLASS(klass)->fill = x5_fill;
}

/* 以取帧时间作为直播时间戳，避免累积处理延迟。 */
static void x5_src_init(X5Src *src) {
    GstBaseSrc *base = GST_BASE_SRC(src);
    gst_base_src_set_live(base, TRUE);
    gst_base_src_set_format(base, GST_FORMAT_TIME);
    gst_base_src_set_do_timestamp(base, TRUE);
    gst_base_src_set_blocksize(base, FRAME_BUFFER_SIZE(SD_WIDTH, SD_HEIGHT));
}

/* 只有显式选择此元素时才使用板卡的相机后端。 */
static gboolean register_source(GstPlugin *plugin) {
    return gst_element_register(plugin, "x5imx219src", GST_RANK_NONE, x5_src_get_type());
}

GST_PLUGIN_DEFINE(GST_VERSION_MAJOR, GST_VERSION_MINOR, x5imx219,
    "X5 CSI camera source", register_source, "1.0", "Apache-2.0", PACKAGE,
    "https://github.com/LuYongping/wonderduck")
