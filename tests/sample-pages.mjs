// In-memory messages, ordered newest first. No database, network or settings.
const at = iso => Date.parse(iso + '+08:00') / 1000
const row = (content, createTime) => ({
  localType: 1, createTime, senderUsername: 'sample', isSend: false, content
})
const midnight = at('2027-01-01T00:00:00')
const rows = {
  midnight: [
    row('元旦', midnight),
    row('跨年夜', midnight - 1),
    row('早上', midnight - 86400),
    row('前一天', midnight - 86401)
  ],
  busy: Array.from({ length: 241 }, (_, i) =>
    row(i === 240 ? '改期' : '话题 ' + i, midnight - i)),
  long: [row('甲'.repeat(4000) + '改期', midnight)],
  partial: [row('第一个分片', midnight)]
}

export async function openReader() {
  return {
    async getMessagesWithShards(talker, size, offset, from) {
      const sample = rows[talker]
      if (!sample) return { success: false }
      const available = sample.filter(r => from === undefined || r.createTime >= from)
      const failed = Number(talker === 'partial')
      return {
        success: true,
        messages: available.slice(offset, offset + size),
        shards: { scanned: 1 + failed, opened: 1, failed }
      }
    }
  }
}
