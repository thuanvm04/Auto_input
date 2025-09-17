
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

import  time, platform,re

# ===== Console UTF-8 (Windows) =====
# if os.name == "nt":
#     try:
#         sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
#         sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
#     except Exception:
#         pass

# ===== LOG =====
def log(msg): print(time.strftime("[%H:%M:%S]"), msg)
EXTRA_WAIT = 12

# ===== CLICK/TEXT UTILS =====
def safe_click(driver, actions, el, label):
    try:
        driver.execute_script("arguments[0].scrollIntoView({block:'center', inline:'center'});", el)
        time.sleep(0.2)
    except Exception:
        pass
    for how in ("actions", "js", "offset"):
        try:
            if how == "actions":
                actions.move_to_element(el).click().perform()
            elif how == "js":
                driver.execute_script("arguments[0].click();", el)
            else:
                rect = driver.execute_script(
                    "const r=arguments[0].getBoundingClientRect();return {w:r.width,h:r.height};", el
                )
                if rect["w"] > 1 and rect["h"] > 1:
                    actions.move_to_element_with_offset(el, rect["w"]/2, rect["h"]/2).click().perform()
            log(f"Clicked ({how}): {label}")
            return True
        except Exception:
            pass
    log(f"[WARN] Could not click: {label}")
    return False

def replace_text_safe(node, text_):
    meta = Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL
    node.send_keys(meta, "a")
    node.send_keys(Keys.BACKSPACE)
    node.send_keys(text_)

# ===== Helpers =====
def get_widget_id(widget):
    did = widget.get_attribute("data-id")
    if did:
        return did
    cls = widget.get_attribute("class") or ""
    m = re.search(r"elementor-element-([a-f0-9]{8})", cls)
    return m.group(1) if m else None

def select_widget_in_panel(driver, widget):
    wid = get_widget_id(widget)
    if not wid:
        return False
    driver.switch_to.default_content()
    try:
        ok = driver.execute_script("""
            const id = arguments[0];
            try {
                if (typeof $e !== 'undefined' && $e.run) {
                    $e.run('document/elements/select', { id });
                    return true;
                }
            } catch (e) {}
            return false;
        """, wid)
        return bool(ok)
    finally:
        try:
            iframe = WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "iframe#elementor-preview-iframe"))
            )
            driver.switch_to.frame(iframe)
        except Exception:
            pass

def set_heading_title_via_sidebar(driver, wait, text_):
    driver.switch_to.default_content()
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "#elementor-panel")))
    try:
        content_tab = driver.find_element(By.CSS_SELECTOR, ".elementor-panel .elementor-control-tabs-wrapper [data-tab='content']")
        if "active" not in content_tab.get_attribute("class"):
            content_tab.click(); time.sleep(0.2)
    except Exception:
        pass
    title_inp = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[data-setting='title']")))
    title_inp.click()
    meta = Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL
    title_inp.send_keys(meta, "a"); title_inp.send_keys(Keys.BACKSPACE); title_inp.send_keys(text_)
    driver.execute_script("arguments[0].blur();", title_inp)

def try_pen_then_sidebar(driver, wait, actions, widget, label, new_text):
    """Thử inline edit; nếu thất bại thì fallback sidebar (áp dụng cho mọi heading)."""
    # --- Thử inline edit ---
    try:
        overlay = widget.find_element(By.CSS_SELECTOR, ".elementor-element-overlay")
        target = overlay
    except Exception:
        target = widget.find_element(By.CSS_SELECTOR, ".elementor-widget-container")

    if not safe_click(driver, actions, target, f"{label} widget"):
        return False

    try:
        h = widget.find_element(By.CSS_SELECTOR, ".elementor-heading-title")
    except Exception:
        h = None

    if h is not None:
        for way in ("double", "single", "focus", "enter"):
            try:
                if way == "double":
                    actions.move_to_element(h).double_click(h).perform()
                elif way == "single":
                    safe_click(driver, actions, h, f"{label} heading")
                elif way == "focus":
                    driver.execute_script("arguments[0].focus();", h)
                else:
                    h.send_keys(Keys.ENTER)

                time.sleep(0.25)
                if "elementor-inline-editing" in (h.get_attribute("class") or ""):
                    replace_text_safe(h, new_text)
                    driver.execute_script("arguments[0].blur();", h)
                    return True
            except Exception:
                pass

    # --- Fallback: sidebar ---
    if not select_widget_in_panel(driver, widget):
        log(f"{label} WARN cannot select widget in panel")
        return False
    try:
        set_heading_title_via_sidebar(driver, wait, new_text)
        iframe = wait.until(lambda d: d.find_element(By.CSS_SELECTOR, "iframe#elementor-preview-iframe"))
        driver.switch_to.frame(iframe)
        return True
    except Exception as e:
        log(f"{label} sidebar fail: {e}")
        return False

def edit_headings_bulk_visual_order(driver, wait, actions, new_texts):
    """Sửa nhiều heading theo thứ tự hiển thị (lấy trực tiếp widget heading)."""
    nodes = driver.find_elements(By.CSS_SELECTOR, "div.elementor-widget-heading")
    usable = []
    for w in nodes:
        try:
            rect = driver.execute_script(
                "const r=arguments[0].getBoundingClientRect();return {t:r.top,l:r.left,w:r.width,h:r.height};", w
            )
            if rect["w"] > 1 and rect["h"] > 1:
                usable.append((w, rect["t"], rect["l"]))
        except Exception:
            pass
    usable.sort(key=lambda x: (x[1], x[2]))
    widgets = [w for (w, _, _) in usable]

    n = min(len(widgets), len(new_texts))
    log(f"Found {len(widgets)} visible heading widgets; will update {n}")

    updated = 0
    for i in range(n):
        w = widgets[i]
        if try_pen_then_sidebar(driver, wait, actions, w, f"[vis {i}]", new_texts[i]):
            log(f"[vis {i}] UPDATED -> {new_texts[i]}")
            updated += 1
        else:
            log(f"[vis {i}] WARN cannot update; skipped")

    log(f"Done. Updated {updated}/{n}.")
    return updated
