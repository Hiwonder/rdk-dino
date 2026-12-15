/* SPDX-License-Identifier: LGPL-2.1-or-later
 * 仅供 Jammy 1.20.3 的 gstwebrtcbin.c 使用。代次、计数及 libnice 的操作均由 PC_LOCK 保护。
 */
#include <gio/gio.h>

#define X5_MDNS_STREAMS "wonderduck-x5-mdns-streams"

typedef struct {
  gchar *ufrag, *pwd;
  GCancellable *cancel;
  GThreadPool *pools[2];
  guint pending;
  gboolean end_pending;
} X5MdnsGeneration;

typedef struct {
  GWeakRef peer;
  guint mline;
  GCancellable *cancel;
  GResolverNameLookupFlags family;
  gchar *prefix, *host, *suffix;
  GList *addresses;
  gint64 started;
} X5MdnsLookup;

/* 关闭或 ICE restart 时允许正在退出的查询自行释放，避免 PC 线程等待 DNS。 */
static void
x5_mdns_generation_free (gpointer data)
{
  X5MdnsGeneration *gen = data;
  g_cancellable_cancel (gen->cancel);
  for (guint i = 0; i < G_N_ELEMENTS (gen->pools); i++)
    if (gen->pools[i])
      g_thread_pool_free (gen->pools[i], TRUE, FALSE);
  g_object_unref (gen->cancel);
  g_free (gen->ufrag);
  g_free (gen->pwd);
  g_free (gen);
}

/* BUNDLE 的多个 m-line 可共用一个 stream，远端凭据发生变化才开启新代次。 */
static X5MdnsGeneration *
x5_mdns_credentials (GstWebRTCBin *pc, GstWebRTCICEStream *stream,
    const gchar *ufrag, const gchar *pwd)
{
  GHashTable *streams = g_object_get_data (G_OBJECT (pc), X5_MDNS_STREAMS);
  if (!streams) {
    streams = g_hash_table_new_full (g_direct_hash, g_direct_equal, NULL,
        x5_mdns_generation_free);
    g_object_set_data_full (G_OBJECT (pc), X5_MDNS_STREAMS, streams,
        (GDestroyNotify) g_hash_table_unref);
  }
  X5MdnsGeneration *gen = g_hash_table_lookup (streams, stream);
  if (!gen || g_strcmp0 (gen->ufrag, ufrag) || g_strcmp0 (gen->pwd, pwd)) {
    gen = g_new0 (X5MdnsGeneration, 1);
    gen->ufrag = g_strdup (ufrag);
    gen->pwd = g_strdup (pwd);
    gen->cancel = g_cancellable_new ();
    g_hash_table_replace (streams, stream, gen);
  }
  return gen;
}

/* 即使会话先结束，任务也只持有独立的字符串和可取消令牌。 */
static void
x5_mdns_lookup_free (gpointer data)
{
  X5MdnsLookup *lookup = data;
  g_weak_ref_clear (&lookup->peer);
  g_object_unref (lookup->cancel);
  g_free (lookup->prefix);
  g_free (lookup->host);
  g_free (lookup->suffix);
  g_resolver_free_addresses (lookup->addresses);
  g_free (lookup);
}

/* 在原 PC 任务队列重查映射和代次，分别提交各地址族已经就绪的结果。 */
static GstStructure *
x5_mdns_deliver (GstWebRTCBin *pc, gpointer data)
{
  X5MdnsLookup *lookup = data;
  GstWebRTCICEStream *stream = _find_ice_stream_for_session (pc, lookup->mline);
  GHashTable *streams = g_object_get_data (G_OBJECT (pc), X5_MDNS_STREAMS);
  X5MdnsGeneration *gen = streams ? g_hash_table_lookup (streams, stream) : NULL;
  if (!gen || gen->cancel != lookup->cancel)
    return NULL;

  GST_INFO_OBJECT (pc, "X5 mDNS %s: %u addresses in %" G_GINT64_FORMAT " ms",
      lookup->family == G_RESOLVER_NAME_LOOKUP_FLAGS_IPV4_ONLY ? "A" : "AAAA",
      g_list_length (lookup->addresses), (g_get_monotonic_time () - lookup->started) / 1000);
  for (GList *it = lookup->addresses; it; it = it->next) {
    g_autofree gchar *ip = g_inet_address_to_string (it->data);
    g_autofree gchar *candidate = g_strconcat (lookup->prefix, ip, lookup->suffix, NULL);
    gst_webrtc_ice_add_candidate (pc->priv->ice, stream, candidate);
  }
  if (--gen->pending == 0 && gen->end_pending) {
    gen->end_pending = FALSE;
    gst_webrtc_ice_add_candidate (pc->priv->ice, stream, NULL);
  }
  return NULL;
}

/* GIO 的线程默认事件循环在 mediad 中不一定运行，完成时显式投回 PC。 */
static void
x5_mdns_resolve (gpointer data, gpointer unused G_GNUC_UNUSED)
{
  X5MdnsLookup *lookup = data;
  if (!g_cancellable_is_cancelled (lookup->cancel)) {
    g_autoptr (GResolver) resolver = g_resolver_get_default ();
    lookup->addresses = g_resolver_lookup_by_name_with_flags (resolver, lookup->host,
        lookup->family, lookup->cancel, NULL);
  }
  if (g_cancellable_is_cancelled (lookup->cancel)) {
    x5_mdns_lookup_free (lookup);
    return;
  }
  GstWebRTCBin *pc = g_weak_ref_get (&lookup->peer);
  if (!pc) {
    x5_mdns_lookup_free (lookup);
    return;
  }
  /* 关闭中的 PC 同样会调用任务的释放函数。 */
  gst_webrtc_bin_enqueue_task (pc, x5_mdns_deliver, lookup, x5_mdns_lookup_free, NULL);
  gst_object_unref (pc);
}

/* 仅识别 ICE connection-address 字段，避免匹配 foundation、raddr 或扩展字段。 */
static gboolean
x5_mdns_address (const gchar *candidate, const gchar **start, const gchar **end)
{
  if (!g_str_has_prefix (candidate, "a=candidate:"))
    return FALSE;
  const gchar *field = candidate;
  for (guint i = 0; i < 4; i++) {
    field = strchr (field, ' ');
    if (!field)
      return FALSE;
    while (*field == ' ')
      field++;
  }
  const gchar *space = strchr (field, ' ');
  if (!space)
    return FALSE;
  const gchar *last = space > field && space[-1] == '.' ? space - 1 : space;
  if (last - field <= 6 || g_ascii_strncasecmp (last - 6, ".local", 6))
    return FALSE;
  *start = field;
  *end = space;
  return TRUE;
}

/* 数字候选直达原提交路径。每个地址族使用自己的有限工作队列，慢 AAAA 不占用 A 的线程。 */
static void
x5_add_remote_candidate (GstWebRTCBin *pc, GstWebRTCICEStream *stream,
    guint mline, const gchar *candidate)
{
  GHashTable *streams = g_object_get_data (G_OBJECT (pc), X5_MDNS_STREAMS);
  X5MdnsGeneration *gen = streams ? g_hash_table_lookup (streams, stream) : NULL;
  const gchar *start, *end;
  if (!candidate && gen && gen->pending) {
    gen->end_pending = TRUE;
    return;
  }
  if (!candidate || !x5_mdns_address (candidate, &start, &end)) {
    gst_webrtc_ice_add_candidate (pc->priv->ice, stream, candidate);
    return;
  }
  if (!gen)
    gen = x5_mdns_credentials (pc, stream, NULL, NULL);
  if (gen->pending >= 128) {
    GST_WARNING_OBJECT (pc, "Too many pending mDNS candidates for this ICE stream");
    return;
  }
  for (guint i = 0; i < G_N_ELEMENTS (gen->pools); i++) {
    if (!gen->pools[i]) {
      /* 独占池在创建时启动全部线程，避免资源不足时入队成功却无人回报完成。 */
      g_autoptr (GError) error = NULL;
      GThreadPool *pool = g_thread_pool_new_full (x5_mdns_resolve, NULL,
          x5_mdns_lookup_free, 2, TRUE, &error);
      if (error || !pool) {
        GST_WARNING_OBJECT (pc, "Cannot start mDNS %s workers: %s",
            i == 0 ? "A" : "AAAA", error ? error->message : "no pool");
        if (pool)
          g_thread_pool_free (pool, TRUE, FALSE);
        continue;
      }
      gen->pools[i] = pool;
    }
    X5MdnsLookup *lookup = g_new0 (X5MdnsLookup, 1);
    g_weak_ref_init (&lookup->peer, pc);
    lookup->mline = mline;
    lookup->cancel = g_object_ref (gen->cancel);
    lookup->family = i == 0 ? G_RESOLVER_NAME_LOOKUP_FLAGS_IPV4_ONLY : G_RESOLVER_NAME_LOOKUP_FLAGS_IPV6_ONLY;
    lookup->prefix = g_strndup (candidate, start - candidate);
    lookup->host = g_strndup (start, end - start);
    lookup->suffix = g_strdup (end);
    lookup->started = g_get_monotonic_time ();
    gen->pending++;
    g_thread_pool_push (gen->pools[i], lookup, NULL);
  }
}
