import os, json, time
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

WP_EDITOR_URL = "https://ktvworkingdrone.com/ar/wp-admin/post.php?post=9774&action=elementor"
WP_SITE_ROOT  = "https://ktvworkingdrone.com/"
USERNAME = "robert"
PASSWORD = "a8$Lk*Z3n@9Qp^4Xy!6R"
COOKIES_PATH = os.path.expanduser("D:/WSOFTPRO/Automation_menu/wp_ktvworkingdrone_cookies.json")

def log(msg): print(time.strftime("[%H:%M:%S]"), msg)

def save_cookies(driver, path=COOKIES_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(driver.get_cookies(), f, indent=2, ensure_ascii=False)
    log(f"[OK] Saved cookies -> {path}")

def load_cookies(driver, path=COOKIES_PATH):
    if not os.path.exists(path): return False
    try:
        with open(path, "r", encoding="utf-8") as f:
            cookies = json.load(f)
        for c in cookies:
            if "sameSite" in c and c["sameSite"] is None:
                del c["sameSite"]
            driver.add_cookie(c)
        log(f"[OK] Loaded {len(cookies)} cookies from file")
        return True
    except Exception as e:
        log(f"[WARN] Could not load cookies: {e}")
        return False

def logged_in(driver):
    if "wp-login.php" in driver.current_url: return False
    try:
        driver.find_element(By.ID, "wpadminbar")
        return True
    except Exception:
        return "wp-login.php" not in driver.current_url

def login_flow(driver, wait):
    log("Navigate to editor (will redirect to login if needed)")
    driver.get(WP_EDITOR_URL)
    if "wp-login.php" in driver.current_url:
        wait.until(lambda d: d.find_element(By.ID, "user_login")).send_keys(USERNAME)
        driver.find_element(By.ID, "user_pass").send_keys(PASSWORD + Keys.RETURN)
    wait.until(lambda d: "wp-login.php" not in d.current_url)
    log("[OK] Logged in via form")
    driver.get(WP_SITE_ROOT)
    save_cookies(driver)
