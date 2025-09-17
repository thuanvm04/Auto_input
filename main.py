#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import time, platform, os

# ====== Import các module bạn đã tách ======
# login + cấu hình site/cookie
from login_utils import (
    WP_EDITOR_URL, WP_SITE_ROOT, COOKIES_PATH,
    load_cookies, save_cookies, logged_in, login_flow, log
)
# dữ liệu nội dung
from content_data import NEW_HEADINGS, NEW_TEXT_EDITORS
# utils cho headings
from heading_utils import (
    edit_headings_bulk_visual_order,  # sửa headings theo visual order
    # dùng EXTRA_WAIT của heading_utils để chờ Elementor mount
    EXTRA_WAIT as H_EXTRA_WAIT
)
# utils cho text editors
from text_utils import (
    switch_to_preview_iframe,
    collect_texteditor_ids_in_visual_order,
    set_texteditor_via_api_retry,
    open_panel_for_texteditor,
    set_texteditor_via_panel_visual_strict,
    set_texteditor_via_panel_control,
    ensure_preview_updated,
    save_changes,                       # publish/save 1 lần ở cuối
    EXTRA_WAIT as T_EXTRA_WAIT
)

EXTRA_WAIT = max(H_EXTRA_WAIT, T_EXTRA_WAIT)  # dùng giá trị lớn hơn nếu khác nhau


def wait_for_elementor_ready(driver, wait):
    """Vào iframe preview và đợi Elementor mount widgets."""
    log("Wait for Elementor preview iframe…")
    if not switch_to_preview_iframe(driver, wait, retries=8, pause=0.8):
        raise RuntimeError("Cannot enter preview iframe")
    log(f"Extra wait {EXTRA_WAIT}s for Elementor to mount…")
    time.sleep(EXTRA_WAIT)
    # đảm bảo đã có widget trong DOM
    wait.until(lambda d: len(d.find_elements(By.CSS_SELECTOR, "div.elementor-widget")) > 0)


def run_update_headings(driver, wait, actions):
    """Sửa tất cả headings theo thứ tự hiển thị, dùng dữ liệu NEW_HEADINGS."""
    # đảm bảo đang ở trong iframe trước khi thao tác
    switch_to_preview_iframe(driver, wait)
    updated = edit_headings_bulk_visual_order(driver, wait, actions, NEW_HEADINGS)
    log(f"[Headings] Updated {updated}/{min(len(NEW_HEADINGS), updated + (len(NEW_HEADINGS)-updated))}")


def run_update_text_editors(driver, wait):
    """Sửa các Text Editor theo thứ tự hiển thị, áp dụng các lớp fallback đã có."""
    # đảm bảo đang ở trong iframe preview
    switch_to_preview_iframe(driver, wait)

    ids = collect_texteditor_ids_in_visual_order(driver)
    log(f"[TextEditors] Visible: {len(ids)}")
    n = min(len(ids), len(NEW_TEXT_EDITORS))
    log(f"[TextEditors] Will update: {n}")

    updated = 0
    for i in range(n):
        wid = ids[i]
        html = NEW_TEXT_EDITORS[i]
        label = f"[text {i}:{wid}]"

        # (1) Ưu tiên API model ($e.run settings)
        ok_api = set_texteditor_via_api_retry(driver, wid, html, retries=24, sleep_s=0.25)
        if not ok_api:
            # (2) Mở panel cho widget này
            if not switch_to_preview_iframe(driver, wait) or not open_panel_for_texteditor(driver, wait, wid):
                log(f"{label} FAIL open panel")
                continue

            # (2a) Visual/TinyMCE strict
            done = set_texteditor_via_panel_visual_strict(driver, html)
            if not done:
                # (2b) Fallback: Text tab (textarea)
                if set_texteditor_via_panel_control(driver, html):
                    done = True
                else:
                    log(f"{label} WARN update failed (both panel methods)")
                    continue
        # (3) Xác minh preview và ép nếu cần
        if switch_to_preview_iframe(driver, wait):
            ok_preview = ensure_preview_updated(driver, wait, wid, html)
            if not ok_preview:
                log(f"{label} PREVIEW forced")
        updated += 1

    log(f"[TextEditors] Done. Updated {updated}/{n}.")


def main():
    # ===== Khởi tạo Chrome =====
    opts = Options()
    opts.add_argument("--start-maximized")
    # opts.add_argument("--headless=new")  # nếu cần chạy không UI
    driver = webdriver.Chrome(options=opts)
    wait   = WebDriverWait(driver, 45)
    actions = ActionChains(driver)

    try:
        # ===== Đăng nhập ưu tiên cookie =====
        if not os.path.exists(COOKIES_PATH):
            log("No cookie file -> login and save cookies")
            login_flow(driver, wait)
        else:
            log("Cookie file -> try load")
            driver.get(WP_SITE_ROOT)
            if load_cookies(driver):
                driver.refresh(); time.sleep(1)
            driver.get(WP_EDITOR_URL)
            if not logged_in(driver):
                log("Cookies invalid -> re-login")
                login_flow(driver, wait)

        # Bảo đảm đang ở trang editor
        if "action=elementor" not in driver.current_url:
            driver.get(WP_EDITOR_URL)

        # ===== Elementor sẵn sàng =====
        wait_for_elementor_ready(driver, wait)

        # ===== 1) Sửa Headings =====
        run_update_headings(driver, wait, actions)

        # ===== 2) Sửa Text Editors =====
        run_update_text_editors(driver, wait)

        # ===== 3) Lưu/Publish 1 lần ở cuối =====
        driver.switch_to.default_content()
        save_changes(driver, wait)  # ngôn ngữ-trung-lập, ưu tiên $e.run rồi fallback nút/hotkey

        # Giữ tab mở để kiểm tra thủ công nếu muốn
        input("Press Enter to close…")

    finally:
        driver.quit()


if __name__ == "__main__":
    main()
