#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import TimeoutException, StaleElementReferenceException
import  time, platform, re


def log(msg): print(time.strftime("[%H:%M:%S]"), msg)
EXTRA_WAIT = 12

# ===== UTIL =====
def switch_to_preview_iframe(driver, wait, retries=5, pause=0.6):
    for _ in range(retries):
        try:
            driver.switch_to.default_content()
            iframe = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "iframe#elementor-preview-iframe")))
            driver.switch_to.frame(iframe)
            driver.find_elements(By.CSS_SELECTOR, "div.elementor-widget")
            return True
        except (StaleElementReferenceException, TimeoutException, Exception):
            time.sleep(pause)
    return False

def is_really_visible(driver, el):
    try:
        return driver.execute_script("""
            const el = arguments[0];
            if (!el) return false;
            const s = getComputedStyle(el);
            if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity === 0) return false;
            const r = el.getBoundingClientRect();
            if (r.width <= 2 || r.height <= 2) return false;
            return true;
        """, el)
    except Exception:
        return False

def collect_texteditor_ids_in_visual_order(driver):
    nodes = driver.find_elements(By.CSS_SELECTOR, "div.elementor-widget-text-editor.elementor-element")
    items = []
    for w in nodes:
        try:
            if not is_really_visible(driver, w):
                continue
            did = w.get_attribute("data-id")
            if not did:
                cls = w.get_attribute("class") or ""
                m = re.search(r"elementor-element-([a-f0-9]{8})", cls)
                did = m.group(1) if m else None
            if not did:
                continue
            rect = driver.execute_script(
                "const r=arguments[0].getBoundingClientRect(); return {t:r.top,l:r.left};", w
            )
            items.append((did, rect["t"], rect["l"]))
        except Exception:
            pass
    items.sort(key=lambda t: (t[1], t[2]))
    return [did for (did, _, _) in items]

def wait_wysiwyg_panel_ready(driver, timeout=10):
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "#elementor-panel .elementor-control-type-wysiwyg"))
        )
        return True
    except TimeoutException:
        return False

def open_panel_for_texteditor(driver, wait, widget_id):
    # Ưu tiên chọn bằng API (không phụ thuộc hover)
    try:
        driver.switch_to.default_content()
        selected = driver.execute_script("""
            const id = arguments[0];
            try { if (typeof $e !== 'undefined' && $e.run) { $e.run('document/elements/select', { id }); return true; } }
            catch(e){}
            return false;
        """, widget_id)
        if selected and wait_wysiwyg_panel_ready(driver, 12):
            # đảm bảo ở tab Content
            try:
                driver.execute_script("""
                    try{
                      const tab = document.querySelector('#elementor-panel .elementor-control-tabs-wrapper [data-tab="content"]');
                      if (tab && !tab.classList.contains('active')) tab.click();
                    }catch(e){}
                """)
            except Exception:
                pass
            return True
    except Exception:
        pass

    # Fallback hover/click trong iframe
    try:
        driver.switch_to.default_content()
        iframe = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "iframe#elementor-preview-iframe")))
        driver.switch_to.frame(iframe)
    except Exception:
        return False
    sel = (
        f'div.elementor-widget-text-editor[data-id="{widget_id}"], '
        f'div.elementor-widget-text-editor.elementor-element-{widget_id}'
    )
    widget = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, sel)))
    driver.execute_script("""
        const el = arguments[0];
        el.scrollIntoView({block:'center', inline:'center'});
        window.scrollBy(0, -140);
    """, widget)
    time.sleep(0.35)
    clicked = False
    try:
        ActionChains(driver).move_to_element(widget).perform()
        time.sleep(0.5)
        btns = widget.find_elements(
            By.CSS_SELECTOR,
            ".elementor-editor-element-settings .elementor-editor-element-edit, .elementor-element-overlay .elementor-editor-element-edit"
        )
        for b in btns:
            try:
                ActionChains(driver).move_to_element(b).click(b).perform()
                clicked = True
                break
            except Exception:
                continue
    except Exception:
        pass
    if not clicked:
        try:
            driver.execute_script("""
                const w = arguments[0];
                const evts = ['mouseover','mouseenter','mousemove'];
                evts.forEach(t => w.dispatchEvent(new MouseEvent(t, {bubbles:true, cancelable:true, view:window})));
                let btn = w.querySelector('.elementor-editor-element-settings .elementor-editor-element-edit') ||
                          w.querySelector('.elementor-element-overlay .elementor-editor-element-edit');
                if (btn) btn.click();
            """, widget)
            clicked = True
        except Exception:
            pass
    if not clicked:
        try:
            cont = widget.find_element(By.CSS_SELECTOR, ".elementor-widget-container")
            ActionChains(driver).move_to_element(cont).double_click(cont).perform()
            clicked = True
        except Exception:
            pass
    if not clicked:
        try:
            cont = widget.find_element(By.CSS_SELECTOR, ".elementor-widget-container")
            ActionChains(driver).move_to_element(cont).click(cont).perform()
            clicked = True
        except Exception:
            pass
    if not clicked:
        return False

    driver.switch_to.default_content()
    ok = wait_wysiwyg_panel_ready(driver, 12)
    try:
        driver.execute_script("""
            try{
              const tab = document.querySelector('#elementor-panel .elementor-control-tabs-wrapper [data-tab="content"]');
              if (tab && !tab.classList.contains('active')) tab.click();
            }catch(e){}
        """)
    except Exception:
        pass
    return ok

# ===== preview helpers =====
def get_preview_widget_by_id(driver, wait, widget_id):
    sel = (
        f'div.elementor-widget-text-editor[data-id="{widget_id}"], '
        f'div.elementor-widget-text-editor.elementor-element-{widget_id}'
    )
    return wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, sel)))

def ensure_preview_updated(driver, wait, widget_id, expected_html):
    w = get_preview_widget_by_id(driver, wait, widget_id)
    html_now = driver.execute_script(
        "return arguments[0].querySelector('.elementor-widget-container')?.innerHTML || '';",
        w
    ) or ""
    if expected_html.strip() in html_now:
        return True
    driver.execute_script("""
        const w = arguments[0], html = arguments[1];
        const cont = w.querySelector('.elementor-widget-container');
        if (cont) cont.innerHTML = html;
    """, w, expected_html)
    driver.switch_to.default_content()
    try:
        driver.execute_script("""
            try {
                if (typeof $e !== 'undefined' && $e.internal) {
                    $e.internal('document/store').update('dirty', true);
                }
            } catch(e) {}
        """)
    finally:
        switch_to_preview_iframe(driver, wait)
    w2 = get_preview_widget_by_id(driver, wait, widget_id)
    html_now2 = driver.execute_script(
        "return arguments[0].querySelector('.elementor-widget-container')?.innerHTML || '';",
        w2
    ) or ""
    return expected_html.strip() in html_now2

# ===== đặt nội dung qua API (model) – có retry =====
def set_texteditor_via_api_retry(driver, widget_id, html_content, retries=24, sleep_s=0.25):
    driver.switch_to.default_content()
    for _ in range(retries):
        try:
            ok = driver.execute_script("""
                try{
                  const id = arguments[0], html = arguments[1];
                  if (typeof $e !== 'undefined' && $e.run){
                    $e.run('document/elements/settings', {
                      id, settings: { editor: html }, options: { external: true }
                    });
                    try{ $e.internal('document/store').update('dirty', true); }catch(e){}
                    return true;
                  }
                }catch(e){}
                return false;
            """, widget_id, html_content)
            if ok: return True
        except Exception:
            pass
        time.sleep(sleep_s)
    return False

# ===== ép mount TinyMCE rồi set qua Visual (ưu tiên) =====
def wait_tinymce_for_current_panel(driver, timeout=8):
    """
    Đảm bảo Visual/TinyMCE của control đang mở đã mount.
    Trả về (ok, textarea_id).
    """
    driver.switch_to.default_content()
    try:
        wysi = WebDriverWait(driver, 12).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "#elementor-panel .elementor-control-type-wysiwyg"))
        )
    except TimeoutException:
        return (False, "")
    # bấm Visual để kích mount
    try:
        driver.execute_script("""
            try{
              const root = arguments[0];
              const btn = root.querySelector('.wp-switch-editor.switch-tmce');
              if (btn) btn.click();
            }catch(e){}
        """, wysi)
    except Exception:
        pass
    ta_id = driver.execute_script("""
        const root = arguments[0];
        const ta = root.querySelector('textarea, .wp-editor-area');
        return ta ? (ta.id || '') : '';
    """, wysi) or ""
    if not ta_id:
        return (False, "")
    t0 = time.time()
    while time.time() - t0 < timeout:
        ok = driver.execute_script("""
            const id = arguments[0];
            if (!window.tinymce) return false;
            let ed = null;
            try { ed = tinymce.get(id); } catch(e) {}
            if (!ed && tinymce.editors && tinymce.editors.length) {
                ed = tinymce.editors.find(e => e && e.id === id) || null;
            }
            if (!ed) return false;
            try {
                if (ed.initialized) return true;
                const b = ed.getBody && ed.getBody();
                if (b) return true;
            } catch(e){}
            return false;
        """, ta_id)
        if ok:
            return (True, ta_id)
        time.sleep(0.2)
    return (False, ta_id)

def set_texteditor_via_panel_visual_strict(driver, html_content):
    """Ghi nội dung qua đúng TinyMCE editor của control hiện tại (sau khi ép mount)."""
    ok, ta_id = wait_tinymce_for_current_panel(driver, timeout=8)
    if not ok or not ta_id:
        return False
    return bool(driver.execute_script("""
        const id = arguments[0], html = arguments[1];
        try{
            let ed = null;
            try { ed = tinymce.get(id); } catch(e) {}
            if (!ed && tinymce.editors && tinymce.editors.length) {
                ed = tinymce.editors.find(e => e && e.id === id) || null;
            }
            if (!ed) return false;
            ed.focus();
            ed.setContent(html, { format: 'raw' });
            ed.fire('change');
            ed.nodeChanged && ed.nodeChanged();
            ed.undoManager && ed.undoManager.add();
            ed.save();
            return true;
        }catch(e){ return false; }
    """, ta_id, html_content))

# ===== đặt nội dung trực tiếp TEXT tab (textarea) – fallback khi Visual không mount =====
def set_texteditor_via_panel_control(driver, html_content):
    """
    Switch sang tab 'Text', ghi vào textarea[data-setting="editor"], dispatch input/change,
    rồi bật lại 'Visual' để sync TinyMCE.
    """
    try:
        driver.switch_to.default_content()
        wysi = WebDriverWait(driver, 12).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "#elementor-panel .elementor-control-type-wysiwyg"))
        )
        # 1) Text tab
        try:
            driver.execute_script("""
                try{
                  const w = arguments[0];
                  const btn = w.querySelector('.wp-switch-editor.switch-html');
                  if (btn) btn.click();
                }catch(e){}
            """, wysi)
            time.sleep(0.2)
        except Exception:
            pass
        # 2) Ghi vào textarea
        ok = driver.execute_script("""
            const root = arguments[0], html = arguments[1];
            const ta = root.querySelector('textarea[data-setting="editor"], .wp-editor-area[data-setting="editor"]') ||
                       root.querySelector('textarea, .wp-editor-area');
            if (!ta) return false;
            ta.value = html;
            ta.dispatchEvent(new Event('input', {bubbles:true}));
            ta.dispatchEvent(new Event('change', {bubbles:true}));
            return true;
        """, wysi, html_content)
        # 3) Bật lại Visual
        try:
            driver.execute_script("""
                try{
                  const w = arguments[0];
                  const btn = w.querySelector('.wp-switch-editor.switch-tmce');
                  if (btn) btn.click();
                }catch(e){}
            """, wysi)
        except Exception:
            pass
        # 4) Mark dirty
        try:
            driver.execute_script("""
                try { if (typeof $e!=='undefined' && $e.internal) { $e.internal('document/store').update('dirty', true); } } catch(e){}
            """)
        except Exception:
            pass
        return bool(ok)
    except Exception:
        return False

# ===== save/publish =====
def save_changes(driver, wait):
    log("Saving… (API → button → hotkey)")
    try:
        ok = driver.execute_script("""
            try { if (typeof $e !== 'undefined' && $e.run) { $e.run('document/save/default'); return true; } }
            catch(e){ return false; }
        """)
        if ok:
            try:
                WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, ".elementor-toast, .elementor-message-success"))
                )
            except TimeoutException:
                pass
            log("[OK] $e.run save")
            return
    except Exception:
        pass

    try:
        btn = WebDriverWait(driver, 25).until(
            EC.element_to_be_clickable((
                By.CSS_SELECTOR,
                "#elementor-panel-saver-button, #elementor-panel-saver-button-publish, button.elementor-panel-saver"
            ))
        )
        btn.click()
        WebDriverWait(driver, 30).until_not(
            EC.presence_of_element_located((By.CSS_SELECTOR, "button[aria-busy='true']"))
        )
        log("[OK] Button save")
        return
    except Exception:
        pass

    try:
        body = driver.find_element(By.TAG_NAME, "body")
        meta = Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL
        body.send_keys(meta, "s")
        log("[OK] Hotkey save")
    except Exception:
        log("[ERR] Cannot save at all")
