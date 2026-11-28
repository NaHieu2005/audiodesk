"""Optional local browser smoke. Requires Chrome and `uv sync --group browser`."""

import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import expect, sync_playwright


def browser_checks(url):
    target = Path("reports/screenshots")
    target.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome"))
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        page.get_by_role("heading", name="Chào mừng trở lại.").wait_for()
        page.screenshot(path=str(target / "login.png"), full_page=True)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        page.get_by_text("Xin chào, Anh.", exact=True).wait_for()
        expect(page.get_by_role("button", name="Sản phẩm cần đổi trả")).to_be_enabled()
        page.screenshot(path=str(target / "customer.png"), full_page=True)
        page.get_by_role("button", name="Sản phẩm", exact=True).click()
        expect(page.locator(".catalog-card")).to_have_count(26)
        images = page.locator(".catalog-card img").evaluate_all(
            "(images) => [...new Set(images.map(i => i.src))]"
        )
        assert len(images) == 11
        for src in images:
            response = page.request.get(src)
            assert response.ok and response.headers["content-type"].startswith("image/"), src
        page.screenshot(path=str(target / "catalog.png"))
        page.get_by_role("button", name="Chụp tai", exact=True).click()
        page.get_by_role("searchbox", name="Tìm sản phẩm").fill("sony 7506")
        expect(page.locator(".catalog-card")).to_have_count(1)
        page.get_by_role("button", name="Xem Sony MDR-7506").click()
        dialog = page.get_by_role("dialog")
        expect(dialog.get_by_role("link", name="Hồ sơ mẫu trên AutoEq")).to_be_visible()
        expect(dialog.get_by_text("Ashley Pomeroy", exact=False)).to_be_visible()
        page.keyboard.press("Escape")
        expect(dialog).not_to_be_visible()
        page.get_by_role("button", name="Trò chuyện", exact=True).click()
        page.get_by_role("textbox", name="Tin nhắn").fill(
            "SF-0009 tai nghe bên trái không có tiếng, tôi muốn đổi hàng"
        )
        page.get_by_role("button", name="Gửi", exact=True).click()
        page.get_by_role("button", name="Xác nhận tạo ticket").wait_for()
        page.screenshot(path=str(target / "proposal.png"), full_page=True)
        page.get_by_role("button", name="Xác nhận tạo ticket").click()
        page.get_by_role("button", name="Xem yêu cầu hỗ trợ", exact=True).wait_for()
        page.reload()
        page.get_by_role("button", name="Xem yêu cầu hỗ trợ", exact=True).wait_for()
        assert page.get_by_role("button", name="Xác nhận tạo ticket").count() == 0
        page.get_by_role("button", name="Đăng xuất", exact=True).click()
        page.get_by_role("button", name="Tài khoản nhân viên").click()
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        page.get_by_role("button", name="Xem chi tiết", exact=True).first.click()
        page.get_by_label("Trạng thái").select_option("reviewing")
        page.get_by_text("status_updated", exact=False).wait_for()
        page.get_by_role("button", name="Tạo bản nháp", exact=True).click()
        expect(page.get_by_text("Âm thanh bất thường", exact=True)).to_be_visible()
        reply = page.get_by_label("Bản nháp gửi khách")
        assert "SF-0009" in reply.input_value()
        reply.fill("Bản nháp do nhân viên chỉnh sửa.")
        expect(page.get_by_role("button", name="Sao chép bản nháp")).to_be_enabled()
        expect(page.get_by_label("Trạng thái")).to_have_value("reviewing")
        page.screenshot(path=str(target / "copilot.png"), full_page=True)
        page.screenshot(path=str(target / "staff.png"), full_page=True)
        page.get_by_role("button", name="Đăng xuất", exact=True).click()
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("button", name="Tài khoản khách hàng").click()
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        page.get_by_role("textbox", name="Tin nhắn").wait_for()
        page.get_by_role("button", name="Xem yêu cầu hỗ trợ", exact=True).wait_for()
        page.get_by_role("button", name="Cuộc trò chuyện mới", exact=True).click()
        expect(page.get_by_role("button", name="Sản phẩm cần đổi trả")).to_be_enabled()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.screenshot(path=str(target / "mobile.png"), full_page=True)
        page.get_by_role("button", name="Sản phẩm", exact=True).click()
        page.get_by_role("button", name="Loa", exact=True).click()
        expect(page.locator(".catalog-card")).to_have_count(3)
        page.get_by_label("Sắp xếp sản phẩm").select_option("ascending")
        expect(page.locator(".catalog-card").first.get_by_role("heading")).to_have_text("Desk Monitor")
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.screenshot(path=str(target / "catalog-mobile.png"), animations="disabled")
        assert not errors, errors
        browser.close()
    print("Browser smoke passed: support flow, staff update, catalog sources, filtering, sorting, mobile.")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_ready(url):
    for _ in range(100):
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("Local smoke server did not become ready")


def main():
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    scratch = root / ".browser-tmp"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as folder:
        api_port, ui_port = free_port(), free_port()
        env = {
            **os.environ,
            "DATABASE_URL": "sqlite:///" + (Path(folder) / "browser.db").as_posix(),
            "PROVIDER": "demo",
            "FRONTEND_ORIGIN": f"http://localhost:{ui_port}",
            "SUPPORTFLOW_API_URL": f"http://127.0.0.1:{api_port}",
        }
        for command in [
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            [sys.executable, "-m", "backend.seed"],
        ]:
            subprocess.run(command, env=env, check=True, stdout=subprocess.DEVNULL)
        processes = []
        try:
            with (Path(folder) / "servers.log").open("w") as log:
                processes.append(
                    subprocess.Popen(
                        [
                            sys.executable,
                            "-m",
                            "uvicorn",
                            "backend.main:app",
                            "--host",
                            "127.0.0.1",
                            "--port",
                            str(api_port),
                        ],
                        env=env,
                        stdout=log,
                        stderr=log,
                    )
                )
                processes.append(
                    subprocess.Popen(
                        [
                            "node",
                            "node_modules/vite/bin/vite.js",
                            "--host",
                            "127.0.0.1",
                            "--port",
                            str(ui_port),
                            "--strictPort",
                        ],
                        cwd=root / "frontend",
                        env=env,
                        stdout=log,
                        stderr=log,
                    )
                )
                wait_ready(f"http://127.0.0.1:{api_port}/api/ready")
                wait_ready(f"http://localhost:{ui_port}")
                browser_checks(f"http://localhost:{ui_port}")
        finally:
            for process in processes:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    )
                else:
                    process.terminate()
            for process in processes:
                process.wait(timeout=10)


if __name__ == "__main__":
    main()
