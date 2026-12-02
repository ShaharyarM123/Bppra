function jobsPath(value) {
  const match = /^\/(?:jobs\/?)?(#job-[a-f0-9]{16})$/.exec(value)
  return '/jobs/' + (match ? match[1] : '')
}

self.addEventListener('push', (event) => {
  if (!event.data) return
  let alert
  try {
    alert = event.data.json()
  } catch {
    return
  }
  if (!alert?.title) return
  const path = jobsPath(alert.url)
  event.waitUntil(self.registration.showNotification(alert.title, {
    body: alert.body,
    tag: alert.tag,
    icon: '/hireloom-192.png',
    data: { path },
  }))
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const target = new URL(jobsPath(event.notification.data?.path), self.location.origin).href
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
    const existing = windows.find((client) => new URL(client.url).origin === self.location.origin)
    if (existing) {
      try {
        const client = await existing.navigate(target)
        if (client) return client.focus()
      } catch {
        // The existing window may have closed while the notification was clicked.
      }
    }
    return self.clients.openWindow(target)
  })())
})
