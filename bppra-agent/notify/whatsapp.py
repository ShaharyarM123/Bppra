"""
WhatsApp group alert - FREE method (WhatsApp Web automation).
Best-effort: session ek baar QR scan se save hota hai (wa_profile).
Unofficial hone ki wajah se rare restriction ho sakti hai - is liye
desktop + ntfy hamesha primary hain.
"""
from pathlib import Path
from .retry_shim import notify_retry


def _driver(profile_dir: str):
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    opts = Options()
    opts.add_argument(f"--user-data-dir={str(Path(profile_dir).absolute())}")
    opts.add_argument("--start-maximized")
    opts.add_argument("--disable-notifications")
    opts.add_argument("--lang=en-US")
    return webdriver.Chrome(options=opts)


def login(profile_dir: str, wait_seconds: int = 120):
    """Ek baar chalayein - QR scan karein, session save rehta hai."""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    print("WhatsApp Web khul raha hai... QR code scan karein (phone > WhatsApp > Linked Devices)")
    d = _driver(profile_dir)
    try:
        d.get("https://web.whatsapp.com/")
        WebDriverWait(d, wait_seconds).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, 'div[contenteditable="true"][data-tab="3"], '
                                  '#side div[contenteditable="true"]')))
        print("LOGIN OK - session save ho gaya. Ab --run se alerts bhej sakte hain.")
    finally:
        d.quit()


@notify_retry
def send_whatsapp(profile_dir: str, group_name: str, message: str) -> bool:
    if not group_name:
        print("[whatsapp] group_name config me nahi - skip")
        return False
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    d = _driver(profile_dir)
    try:
        d.get("https://web.whatsapp.com/")
        # login check (session profile se aata hai)
        search = WebDriverWait(d, 45).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, 'div[contenteditable="true"][data-tab="3"], '
                                  '#side div[contenteditable="true"]')))
        search.click()
        search.clear()
        search.send_keys(group_name)
        # group result ka click
        item = WebDriverWait(d, 20).until(
            EC.presence_of_element_located(
                (By.XPATH, f'//span[@title="{group_name}"]')))
        item.click()
        # message box
        box = WebDriverWait(d, 15).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, 'div[contenteditable="true"][data-tab="10"], '
                                  '#main div[contenteditable="true"][data-tab="6"]')))
        box.click()
        for line in message.split("\n"):
            box.send_keys(line)
            box.send_keys(Keys.SHIFT, Keys.ENTER)
        box.send_keys(Keys.ENTER)
        return True
    finally:
        d.quit()
