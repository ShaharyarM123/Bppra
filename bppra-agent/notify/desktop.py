"""Windows desktop popup (toast notification) - 100% free, offline."""
import sys


def send_desktop(title: str, message: str) -> bool:
    """Windows 10/11 toast popup. Fail ho toh console fallback."""
    try:
        from winotify import Notification, audio
        toast = Notification(
            app_id="BPPRA + Gov Jobs Tracker",
            title=title[:120],
            msg=message[:900],
            duration="long",
        )
        toast.set_audio(audio.Default, loop=False)
        toast.show()
        return True
    except Exception as e:
        # Fallback: console popup (kabhi kabhi toast blocked hota hai)
        print(f"[desktop-popup] {title}\n{message}\n({e})")
        return False
