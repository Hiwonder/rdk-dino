/* 将 GStreamer 的 NV12 帧交给 X5 VPU 编码为 H.264。 */
#include <gst/video/gstvideoencoder.h>
#include <hb_media_codec.h>
#include <string.h>

#define PACKAGE "wonderduck"
#define DEFAULT_BITRATE 800
#define MAX_BITRATE 700000
#define CAP_BITRATE 8000
#define VPU_TIMEOUT_MS 250

GST_DEBUG_CATEGORY_STATIC(x5_h264_debug);
#define GST_CAT_DEFAULT x5_h264_debug

/* X5 的 MediaCodec 要求编码宽、高都按 8 对齐。 */
#define INPUT_CAPS "video/x-raw, format=(string)NV12, width=(int)[256,8192,8], " \
                   "height=(int)[128,4096,8], framerate=(fraction)[1/1,240/1]"
#define OUTPUT_CAPS "video/x-h264, stream-format=(string)byte-stream, " \
                    "alignment=(string)au, profile=(string)constrained-baseline"

static GstStaticPadTemplate sink_template = GST_STATIC_PAD_TEMPLATE(
    "sink", GST_PAD_SINK, GST_PAD_ALWAYS, GST_STATIC_CAPS(INPUT_CAPS));
static GstStaticPadTemplate src_template = GST_STATIC_PAD_TEMPLATE(
    "src", GST_PAD_SRC, GST_PAD_ALWAYS, GST_STATIC_CAPS(OUTPUT_CAPS));

typedef struct {
    GstVideoEncoder parent;
    GstVideoInfo input;
    media_codec_context_t codec;
    gboolean initialized;
    gboolean started;
    gint bitrate;          /* 信令线程可设置，编码线程在帧边界读取。 */
    gint applied_bitrate;  /* 0 表示 VPU 尚未启动，读取时返回目标值。 */
    guint attempted_bitrate;
} X5H264Enc;

typedef GstVideoEncoderClass X5H264EncClass;
G_DEFINE_TYPE(X5H264Enc, x5_h264_enc, GST_TYPE_VIDEO_ENCODER)

enum { PROP_0, PROP_BITRATE };

/* 属性写入来自拥塞控制线程，避免在该线程等待编码或调用 SDK。 */
static void x5_h264_set_property(GObject *object, guint prop_id, const GValue *value,
                                 GParamSpec *spec) {
    X5H264Enc *enc = (X5H264Enc *)object;
    if (prop_id == PROP_BITRATE) {
        guint requested = g_value_get_uint(value);
        g_atomic_int_set(&enc->bitrate, (gint)MIN(requested, CAP_BITRATE));
    } else {
        G_OBJECT_WARN_INVALID_PROPERTY_ID(object, prop_id, spec);
    }
}

/* 启动后返回 SDK 已接受的码率，拥塞控制据此估算当前开销。 */
static void x5_h264_get_property(GObject *object, guint prop_id, GValue *value,
                                 GParamSpec *spec) {
    X5H264Enc *enc = (X5H264Enc *)object;
    if (prop_id == PROP_BITRATE) {
        gint applied = g_atomic_int_get(&enc->applied_bitrate);
        g_value_set_uint(value, (guint)(applied ? applied : g_atomic_int_get(&enc->bitrate)));
    } else {
        G_OBJECT_WARN_INVALID_PROPERTY_ID(object, prop_id, spec);
    }
}

/* 停止和刷新共用销毁路径，释放失败时保留 context，避免覆盖仍占用的实例。 */
static gboolean x5_h264_close_codec(GstVideoEncoder *encoder) {
    X5H264Enc *enc = (X5H264Enc *)encoder;
    if (!enc->initialized)
        return TRUE;
    if (enc->started) {
        int ret = hb_mm_mc_stop(&enc->codec);
        if (ret == 0)
            enc->started = FALSE;
        else
            GST_WARNING_OBJECT(enc, "X5 编码器停止失败，ret=%d", ret);
    }
    int ret = hb_mm_mc_release(&enc->codec);
    if (ret != 0) {
        GST_WARNING_OBJECT(enc, "X5 编码器释放失败，ret=%d", ret);
        return FALSE;
    }
    enc->initialized = FALSE;
    enc->started = FALSE;
    g_atomic_int_set(&enc->applied_bitrate, 0);
    return TRUE;
}

/* 等到收到首帧才申请 VPU 实例，关闭的帧流支路不会占用编码资源。 */
static gboolean x5_h264_open_codec(X5H264Enc *enc) {
    int width = GST_VIDEO_INFO_WIDTH(&enc->input);
    int height = GST_VIDEO_INFO_HEIGHT(&enc->input);
    unsigned fps = gst_util_uint64_scale_round(1, GST_VIDEO_INFO_FPS_N(&enc->input),
                                                  GST_VIDEO_INFO_FPS_D(&enc->input));
    if (!x5_h264_close_codec(GST_VIDEO_ENCODER(enc)))
        return FALSE;
    guint bitrate = (guint)g_atomic_int_get(&enc->bitrate);
    enc->codec = (media_codec_context_t) {
        .encoder = TRUE,
        .codec_id = MEDIA_CODEC_ID_H264,
        .video_enc_params = {
            .width = width,
            .height = height,
            .pix_fmt = MC_PIXEL_FORMAT_NV12,
            /* SDK 要求至少 64 KiB，256×144 测试源也必须满足。 */
            .bitstream_buf_size = MAX(65536, (width * height * 3 / 2 + 1023) & ~1023),
            .frame_buf_count = 3,
            .bitstream_buf_count = 3,
            /* X5 使用 IP GOP 和 IDR 刷新，输出无需重排。 */
            .gop_params = {.gop_preset_idx = 1, .decoding_refresh_type = 2},
            .h264_enc_config = {.h264_profile = MC_H264_PROFILE_BP},
            .rc_params = {.mode = MC_AV_RC_MODE_H264CBR},
        },
    };
    mc_rate_control_params_t *rc = &enc->codec.video_enc_params.rc_params;
    const char *operation = "hb_mm_mc_get_rate_control_config";
    int ret = hb_mm_mc_get_rate_control_config(&enc->codec, rc);
    if (ret != 0)
        goto failed;
    rc->h264_cbr_params.frame_rate = fps;
    rc->h264_cbr_params.intra_period = fps;
    rc->h264_cbr_params.bit_rate = bitrate;
    rc->h264_cbr_params.vbv_buffer_size = 500;

    operation = "hb_mm_mc_initialize";
    if ((ret = hb_mm_mc_initialize(&enc->codec)) != 0)
        goto failed;
    enc->initialized = TRUE;
    operation = "hb_mm_mc_configure";
    if ((ret = hb_mm_mc_configure(&enc->codec)) == 0) {
        /* SDK 的 Baseline 参数只影响 SPS，仍须显式改用 CAVLC。 */
        const mc_h264_entropy_params_t entropy = {.entropy_coding_mode = 0};
        operation = "hb_mm_mc_set_entropy_config";
        ret = hb_mm_mc_set_entropy_config(&enc->codec, &entropy);
    }
    if (ret == 0) {
        /* Baseline 只允许 4×4 变换，SDK 默认使用 High Profile 的 8×8。 */
        const mc_video_transform_params_t transform = {.h264_transform = {0}};
        operation = "hb_mm_mc_set_transform_config";
        ret = hb_mm_mc_set_transform_config(&enc->codec, &transform);
    }
    if (ret == 0) {
        const mc_av_codec_startup_params_t startup = {0};
        operation = "hb_mm_mc_start";
        ret = hb_mm_mc_start(&enc->codec, &startup);
    }
    if (ret != 0)
        goto failed;
    enc->started = TRUE;
    enc->attempted_bitrate = bitrate;
    g_atomic_int_set(&enc->applied_bitrate, (gint)bitrate);
    GST_INFO_OBJECT(enc, "X5 VPU 开始编码 %dx%d @ %u fps，%u kb/s，实例 %d",
                    width, height, fps, bitrate, enc->codec.instance_index);
    return TRUE;

failed:
    GST_ELEMENT_ERROR(enc, RESOURCE, OPEN_WRITE, ("无法启动 X5 H.264 编码器"),
                      ("%s: %d, %dx%d @ %u fps", operation, ret, width, height, fps));
    return FALSE;
}

/* 重新协商尺寸或帧率时，用新参数启动独立的编码序列。 */
static gboolean x5_h264_set_format(GstVideoEncoder *encoder, GstVideoCodecState *state) {
    X5H264Enc *enc = (X5H264Enc *)encoder;
    if (!x5_h264_close_codec(encoder))
        return FALSE;
    enc->input = state->info;
    GstVideoCodecState *output = gst_video_encoder_set_output_state(
        encoder, gst_caps_from_string(OUTPUT_CAPS), state);
    gst_video_codec_state_unref(output);
    return TRUE;
}

/* 保留 SDK 缓冲区的行跨度，按图像平面逐行复制以兼容 GStreamer 的对齐方式。 */
static gboolean x5_h264_copy_frame(const GstVideoFrame *frame, mc_video_frame_buffer_info_t *dst) {
    int width = GST_VIDEO_FRAME_WIDTH(frame);
    int height = GST_VIDEO_FRAME_HEIGHT(frame);
    for (guint plane = 0; plane < 2; ++plane) {
        int rows = plane == 0 ? height : height / 2;
        /* X5 SDK 的 NV12 共用行跨度时，vstride 为 0。 */
        int stride = (plane == 1 && dst->vstride != 0) ? dst->vstride : dst->stride;
        if (stride < width || !dst->vir_ptr[plane] || dst->compSize[plane] < (gsize)stride * rows)
            return FALSE;
        const guint8 *src = GST_VIDEO_FRAME_PLANE_DATA(frame, plane);
        gssize src_stride = GST_VIDEO_FRAME_PLANE_STRIDE(frame, plane);
        guint8 *line = dst->vir_ptr[plane];
        for (int row = 0; row < rows; ++row) {
            memcpy(line + (gsize)row * stride, src + row * src_stride, (gsize)width);
        }
    }
    dst->width = width;
    dst->height = height;
    dst->pix_fmt = MC_PIXEL_FORMAT_NV12;
    return TRUE;
}

/* Wave521 的 Baseline 单参考 IP 流不启用 FMO、ASO 或冗余切片，
 * 但 SDK 的 SPS 未设置 constraint_set1_flag。补上该标记以供 WebRTC 协商，
 * 并从实际 NAL 类型确定 IDR，避免依赖当前 SDK 恒为 0 的 nalu_type 字段。 */
static gboolean x5_h264_fix_sps_and_is_idr(guint8 *bytes, gsize size) {
    gboolean idr = FALSE;
    for (gsize i = 2; i + 1 < size; ++i) {
        if (bytes[i - 2] || bytes[i - 1] || bytes[i] != 1)
            continue;
        guint nal = bytes[i + 1] & 0x1f;
        if (nal == 7 && i + 4 < size && bytes[i + 2] == 66)
            bytes[i + 3] |= 0x40;
        if (nal == 5)
            idr = TRUE;
    }
    return idr;
}

/* 同步兑换一帧和一个 AU，VPU 的内部缓冲区不会被网络端长期持有。 */
static GstFlowReturn x5_h264_handle_frame(GstVideoEncoder *encoder, GstVideoCodecFrame *frame) {
    X5H264Enc *enc = (X5H264Enc *)encoder;
    GstFlowReturn flow = GST_FLOW_ERROR;
    if (!enc->started && !x5_h264_open_codec(enc))
        goto drop_frame;

    guint bitrate = (guint)g_atomic_int_get(&enc->bitrate);
    if (bitrate != enc->attempted_bitrate) {
        mc_rate_control_params_t rc = enc->codec.video_enc_params.rc_params;
        rc.h264_cbr_params.bit_rate = bitrate;
        int ret = hb_mm_mc_set_rate_control_config(&enc->codec, &rc);
        /* 同一目标被 SDK 拒绝后，保留实际码率，等下一次目标变化再尝试。 */
        enc->attempted_bitrate = bitrate;
        if (ret == 0) {
            g_atomic_int_set(&enc->applied_bitrate, (gint)bitrate);
            GST_DEBUG_OBJECT(enc, "X5 VPU 码率更新为 %u kb/s", bitrate);
        } else {
            GST_WARNING_OBJECT(enc, "X5 VPU 无法更新到 %u kb/s，ret=%d", bitrate, ret);
        }
    }
    if (GST_VIDEO_CODEC_FRAME_IS_FORCE_KEYFRAME(frame)) {
        /* SDK 默认将 SPS/PPS 合并到 IDR，PLI 和帧流重连共用这条路径。 */
        int ret = hb_mm_mc_request_idr_frame(&enc->codec);
        if (ret != 0)
            GST_WARNING_OBJECT(enc, "X5 VPU 请求 IDR 失败，ret=%d", ret);
    }

    GstVideoFrame mapped;
    if (!gst_video_frame_map(&mapped, &enc->input, frame->input_buffer, GST_MAP_READ)) {
        GST_ELEMENT_ERROR(enc, RESOURCE, READ, ("无法读取 NV12 帧"), (NULL));
        goto drop_frame;
    }
    media_codec_buffer_t input = {.type = MC_VIDEO_FRAME_BUFFER};
    const char *operation = "hb_mm_mc_dequeue_input_buffer";
    int ret = hb_mm_mc_dequeue_input_buffer(&enc->codec, &input, VPU_TIMEOUT_MS);
    gboolean copied = ret == 0 && x5_h264_copy_frame(&mapped, &input.vframe_buf);
    gst_video_frame_unmap(&mapped);
    if (ret != 0)
        goto sdk_error;
    if (!copied) {
        GST_ELEMENT_ERROR(enc, RESOURCE, WRITE, ("X5 VPU 输入缓冲区布局无效"), (NULL));
        goto drop_frame;
    }

    operation = "hb_mm_mc_queue_input_buffer";
    if ((ret = hb_mm_mc_queue_input_buffer(&enc->codec, &input, VPU_TIMEOUT_MS)) != 0)
        goto sdk_error;
    media_codec_buffer_t output = {0};
    media_codec_output_buffer_info_t info = {0};
    operation = "hb_mm_mc_dequeue_output_buffer";
    if ((ret = hb_mm_mc_dequeue_output_buffer(&enc->codec, &output, &info, VPU_TIMEOUT_MS)) != 0)
        goto sdk_error;

    gsize size = output.vstream_buf.size;
    if (output.type == MC_VIDEO_STREAM_BUFFER && output.vstream_buf.vir_ptr && size > 0) {
        flow = gst_video_encoder_allocate_output_frame(encoder, frame, size);
        if (flow == GST_FLOW_OK) {
            GstMapInfo data;
            if (gst_buffer_map(frame->output_buffer, &data, GST_MAP_WRITE)) {
                memcpy(data.data, output.vstream_buf.vir_ptr, size);
                if (x5_h264_fix_sps_and_is_idr(data.data, size))
                    GST_VIDEO_CODEC_FRAME_SET_SYNC_POINT(frame);
                gst_buffer_unmap(frame->output_buffer, &data);
            } else {
                flow = GST_FLOW_ERROR;
            }
        }
    }
    operation = "hb_mm_mc_queue_output_buffer";
    if ((ret = hb_mm_mc_queue_output_buffer(&enc->codec, &output, VPU_TIMEOUT_MS)) != 0)
        goto sdk_error;
    if (flow == GST_FLOW_OK) {
        /* 禁用 B 帧后，输出的解码顺序和显示顺序一致。 */
        frame->dts = frame->pts;
        return gst_video_encoder_finish_frame(encoder, frame);
    }
    if (flow == GST_FLOW_ERROR)
        GST_ELEMENT_ERROR(enc, RESOURCE, READ, ("无法取得 X5 VPU 编码的访问单元"), (NULL));
    goto drop_frame;

sdk_error:
    GST_ELEMENT_ERROR(enc, STREAM, ENCODE, ("X5 H.264 编码失败"), ("%s: %d", operation, ret));
    flow = GST_FLOW_ERROR;
drop_frame:
    /* 缓冲区若未能归还，由 SDK 停机回收，避免继续用损坏的队列。 */
    x5_h264_close_codec(encoder);
    gst_video_codec_frame_unref(frame);
    return flow;
}

/* 交给 GstVideoEncoder 管理时间戳、关键帧事件和输出缓冲区。 */
static void x5_h264_enc_class_init(X5H264EncClass *klass) {
    GObjectClass *object = G_OBJECT_CLASS(klass);
    object->set_property = x5_h264_set_property;
    object->get_property = x5_h264_get_property;
    g_object_class_install_property(object, PROP_BITRATE,
        g_param_spec_uint("bitrate", "Bitrate", "Target bitrate in kbit/s",
                          1, MAX_BITRATE, DEFAULT_BITRATE,
                          G_PARAM_READWRITE | G_PARAM_STATIC_STRINGS | GST_PARAM_MUTABLE_PLAYING));
    GstElementClass *element = GST_ELEMENT_CLASS(klass);
    gst_element_class_set_static_metadata(element, "X5 H.264 VPU encoder",
        "Codec/Encoder/Video/Hardware", "Encode NV12 with X5 MediaCodec", "WonderDuck");
    gst_element_class_add_static_pad_template(element, &sink_template);
    gst_element_class_add_static_pad_template(element, &src_template);
    klass->set_format = x5_h264_set_format;
    klass->handle_frame = x5_h264_handle_frame;
    klass->stop = x5_h264_close_codec;
    klass->flush = x5_h264_close_codec;
}

/* 默认码率也适用于不经过 webrtcsink 的独立帧流支路。 */
static void x5_h264_enc_init(X5H264Enc *enc) {
    g_atomic_int_set(&enc->bitrate, DEFAULT_BITRATE);
}

/* 仅在 X5 运行时中注册，并排在 x264 之前供 webrtcsink 发现。 */
static gboolean x5_h264_register(GstPlugin *plugin) {
    GST_DEBUG_CATEGORY_INIT(x5_h264_debug, "x5h264enc", 0, "X5 H.264 encoder");
    return gst_element_register(plugin, "x5h264enc", GST_RANK_PRIMARY + 1, x5_h264_enc_get_type());
}

GST_PLUGIN_DEFINE(GST_VERSION_MAJOR, GST_VERSION_MINOR, x5h264,
    "X5 VPU H.264 encoder", x5_h264_register, "1.0", "Apache-2.0", PACKAGE,
    "https://github.com/LuYongping/wonderduck")
