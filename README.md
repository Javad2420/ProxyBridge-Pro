<div align="center">

# ProxyNet

**v1.3.0** · Windows 10 & 11 (64-bit) · Powered by `sing-box`

<p>
  <a href="#persian"><b>فارسی (Persian)</b></a>
   · 
  <a href="#english"><b>English</b></a>
   · 
  <a href="#chinese"><b>简体中文 (Chinese)</b></a>
</p>

<p>
  <img src="https://img.shields.io/badge/Version-1.3.0-0ea5e9?style=for-the-badge" alt="Version" />
  <img src="https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011%20(x64)-2563eb?style=for-the-badge" alt="Platform" />
  <img src="https://img.shields.io/badge/Core-sing--box%20v1.10.7-10b981?style=for-the-badge" alt="Core" />
</p>

</div>

---

<a id="persian"></a>

<div dir="rtl">

## راهنمای فارسی

**ProxyNet** یک نرم‌افزار دسکتاپ سبک و فارسی برای مدیریت پروکسی و تونل کل سیستم در **ویندوز ۱۰ و ۱۱ (۶۴ بیتی)** است که بر پایه هسته **sing-box** و رابط کاربری مدرن ساخته شده و بدون نیاز به تنظیمات پیچیده یا اجرای دستورات PowerShell، ترافیک اینترنت شما را مدیریت و پایدار نگه می‌دارد.

### قابلیت‌های کلیدی

- **پروکسی دستی (داشبورد اصلی):** پشتیبانی از پروتکل‌های `HTTP/HTTPS` و `SOCKS5` (قابل تنظیم برای هر سرور محلی یا راه دور، مانند `HTTP://192.168.1.102:8080`).
- **صفحه اختصاصی سرویس‌های داخلی (WARP / Tor / Psiphon):** اتصال مستقیم به شبکه کلادفلر، تور و سایفون بدون تغییر دادن تنظیمات پروکسی دستی.
- **بی‌نیاز از PowerShell (تنظیم خودکار فایروال):** استفاده از `stack: gvisor` به‌عنوان حالت پیش‌فرض (رفع مشکل مسدود شدن TCP روی پروفایل Public ویندوز) به همراه ثبت خودکار و مخفی قانون فایروال ویندوز (`profile=any`) هنگام نصب و پیش از هر اتصال (سازگار با نسخه پرتابل).
- **خودترمیمی ۵ مرحله‌ای:** در صورت تداخل درایور مجازی `WinTUN` یا نبود دسترسی ادمین، برنامه به‌طور خودکار بین حالت‌های `TUN (gvisor)`، `TUN (mixed)`، حالت ایمن و در نهایت **System Proxy ویندوز** جابه‌جا می‌شود.
- **خروج تمیز و انتظار واقعی برای TUN:** ارسال سیگنال خروج تمیز (`CTRL_C_EVENT`) برای بسته شدن صحیح کارت شبکه `WinTUN` و جلوگیری از باقی ماندن آداپتورهای معیوب (`sing-tun Tunnel`).
- **اتصال مجدد خودکار و نامحدود + Traffic Watchdog:** علاوه بر بررسی زنده بودن هسته و باز بودن پورت پروکسی، عبور واقعی ترافیک اینترنت را به‌طور دوره‌ای بررسی می‌کند و در صورت قطع اتصال یا توقف ترافیک، به‌صورت نامحدود تا برقراری مجدد تلاش می‌کند.
- **اجرا هنگام شروع با ویندوز:** ثبت استاندارد از طریق Windows Task Scheduler (`/RL HIGHEST`) بدون خطای UAC، همراه با گزینه اتصال خودکار پس از اجرا.
- **کنترل از نوار کنار ساعت (System Tray):** قطع و وصل سریع، مشاهده وضعیت لحظه‌ای، به‌روزرسانی IP و کشور، فعال/غیرفعال کردن `Kill Switch` و استارتاپ از کنار ساعت ویندوز.
- **تشخیص خودکار کشور و پرچم رنگی (SVG):** نمایش آی‌پی عمومی، نام فارسی کشور، شهر و پینگ بلافاصله پس از اتصال با پرچم‌های گرافیکی سازگار با ویندوز ۱۰.
- **مسیریابی هوشمند و امنیت:** بایپس برنامه‌های دلخواه (همراه با اسکن برنامه‌های در حال اجرا)، دور زدن سایت‌ها و آی‌پی‌های ایران (`GeoIP/GeoSite`)، مسدودساز تبلیغات (`AdBlock`)، جلوگیری از نشت DNS، **Kill Switch**، جلوگیری از حلقه ترافیک (`ANTI_LOOP`) و هشدار تداخل VPNهای فعال.
- **تب عیب‌یابی خودکار:** بررسی یک‌کلیک سلامت فایل‌های هسته، فایروال، دسترسی ادمین، تداخل VPNها و کپی آسان گزارش خطا.

### سرویس‌های داخلی پشتیبانی‌شده

| سرویس | پروتکل‌ها و حالت‌ها | روش اجرا / هسته مورد نیاز |
| :--- | :--- | :--- |
| **کلادفلر (Cloudflare)** | `WARP` و `Gool` (وارپ در وارپ) با گزینه `--scan`، Endpoint و کلید `WARP+` دلخواه | هسته داخلی `warp-plus.exe` |
| **کلادفلر MASQUE** | پروتکل HTTP/3 کلادفلر + پشتیبانی از آرگومان اضافی | هسته داخلی `usque.exe` **یا** پورت محلی `warp-cli` (پیش‌فرض `40000`) |
| **شبکه تور (Tor)** | `Snowflake`، `obfs4`، `WebTunnel`، `meek-azure` (خواندن خودکار از `pt_config.json`)، اتصال مستقیم و پل سفارشی | `Tor Expert Bundle` **یا** پورت محلی Tor Browser (پیش‌فرض `9150`) |
| **سایفون (Psiphon)** | ۱) سایفون روی کلادفلر (`--cfon`) با انتخاب کشور (بدون نیاز به کانفیگ) — ۲) سایفون مستقل | روش ۱ با `warp-plus.exe` / روش ۲ با پورت محلی `Psiphon3` (پیش‌فرض `1080`) |

### نصب و اجرا

از بخش **Releases** همین مخزن، یکی از دو فایل نسخه آخر را دانلود کنید:

1. **نسخه نصبی (پیشنهادی):** فایل `ProxyNet-Setup-v1.3.0-Win64.exe` را اجرا و نصب کنید (قانون فایروال به‌طور خودکار تنظیم می‌شود).
2. **نسخه پرتابل (بدون نصب):** فایل `ProxyNet-Portable-v1.3.0-Win64.zip` را از حالت فشرده خارج کرده و `ProxyNet.exe` را اجرا کنید.

### نکات مهم

- **تداخل VPNهای دیگر:** هنگام استفاده از حالت `TUN` در ProxyNet، سایر VPNهای فعال (مانند Windscribe، WARP، OpenVPN یا WireGuard) را خاموش کنید.
- **افزودن دستی هسته‌های داخلی (در صورت نیاز):** اگر هر یک از فایل‌های `warp-plus.exe`، `usque.exe` یا `Tor Expert Bundle` به‌صورت خودکار دانلود نشده بود، در پایین صفحه **سرویس‌های داخلی** روی دکمه **«باز کردن پوشه هسته‌ها (plugins)»** کلیک کنید (`%APPDATA%\ProxyNet\plugins`) و فایل‌ها را در پوشه مربوطه (`warp-plus`، `usque` یا `tor`) قرار دهید.
- **حفظ آیکون هنگام ساخت در مخزن جدید:** فایل `assets/icon.ico` خود را در پوشه `assets` قرار دهید؛ اسکریپت `scripts/ensure_icon.py` آیکون اصلی را دست‌نخورده حفظ می‌کند و تنها در صورت نبودنش یک آیکون موقت می‌سازد تا فرآیند ساخت متوقف نشود.

</div>

---

<a id="english"></a>

## English

**ProxyNet** is a lightweight desktop proxy and system-wide tunnel manager for **Windows 10 & 11 (64-bit)** powered by **sing-box**. It features a clean GUI (currently Persian RTL) and is designed to work out of the box without manual PowerShell commands or complex network setup.

### Key Features

- **Manual Proxy (Dashboard):** Supports `HTTP/HTTPS` and `SOCKS5` proxies (configurable for any local or remote proxy, e.g., `HTTP://192.168.1.102:8080`).
- **Built-in Services Page (WARP / Tor / Psiphon):** Connect directly through Cloudflare, Tor, or Psiphon without altering your saved manual proxy settings.
- **Zero-PowerShell Experience (Automatic Firewall):** Uses `stack: gvisor` by default to prevent Windows Public-profile firewall TCP drops, and silently adds an inbound Windows Firewall rule (`profile=any`) both during installation and before each connection (also works in Portable mode).
- **5-Stage Auto-Healing Fallback:** Automatically transitions between `TUN (gvisor)`, `TUN (mixed)`, safe TUN mode (without broken rule-sets), and **Windows System Proxy** if `WinTUN` encounters a conflict or administrator privileges are unavailable.
- **Clean Exit & True TUN Readiness:** Uses `CTRL_C_EVENT` for graceful shutdown of `sing-box` so `WinTUN` closes cleanly without leaving orphaned `sing-tun Tunnel` adapters behind.
- **Unlimited Auto-Reconnect & Traffic Watchdog:** Monitors core health, upstream port reachability, and real end-to-end internet connectivity through the proxy. On disconnection or silent traffic stalls, it automatically retries indefinitely until restored or manually cancelled.
- **Run on Windows Startup:** Registered via Windows Task Scheduler (`/RL HIGHEST`, UAC-safe), with an optional auto-connect on launch toggle.
- **System Tray Controls:** Quick connect/disconnect, live status, IP/country refresh, `Kill Switch` toggle, and startup toggle directly from the Windows notification area.
- **Automatic GeoIP & SVG Flags:** Displays public IP, country, city, and latency immediately after connecting, using embedded colored **SVG flags** for crisp rendering on Windows 10.
- **Smart Routing & Security:** Per-app bypass (with running process scanner), Iran `GeoIP/GeoSite` bypass, AdBlock, DNS leak protection, **Kill Switch**, anti-loop process protection, and conflicting VPN detection.
- **Self-Diagnostics Tab:** One-click verification of core files, firewall rules, admin status, conflicting VPNs, and proxy reachability with copyable logs.

### Supported Built-in Services

| Service | Modes & Protocols | Core / Execution Method |
| :--- | :--- | :--- |
| **Cloudflare** | `WARP` & `Gool` (WARP-in-WARP) with `--scan`, custom endpoint, and optional `WARP+` key | Built-in `warp-plus.exe` |
| **Cloudflare MASQUE** | Cloudflare HTTP/3 protocol + optional extra CLI arguments | Built-in `usque.exe` **or** local `warp-cli` port (default `40000`) |
| **Tor Network** | `Snowflake`, `obfs4`, `WebTunnel`, `meek-azure` (auto-loaded from `pt_config.json`), Direct, and custom bridges | `Tor Expert Bundle` **or** local Tor Browser port (default `9150`) |
| **Psiphon** | 1) Psiphon over WARP (`--cfon`) with country selector (no config needed) — 2) Standalone Psiphon | Mode 1 via `warp-plus.exe` / Mode 2 via local `Psiphon3` port (default `1080`) |

### Download & Installation

Download the latest build from the **Releases** section of this repository:

1. **Installer (Recommended):** Run `ProxyNet-Setup-v1.3.0-Win64.exe` (automatically configures the Windows Firewall rule and removes it on uninstall).
2. **Portable:** Extract `ProxyNet-Portable-v1.3.0-Win64.zip` and launch `ProxyNet.exe`.

### Notes

- **Conflicting VPNs:** Disable other active VPN clients (such as Windscribe, WARP, OpenVPN, or WireGuard) while using ProxyNet in `TUN` mode.
- **Manual Plugin Placement (Optional):** If any optional core (`warp-plus.exe`, `usque.exe`, or `Tor Expert Bundle`) was skipped during automated builds, click **Open Plugins Folder** at the bottom of the Built-in Services page (`%APPDATA%\ProxyNet\plugins`) and place the files inside `warp-plus`, `usque`, or `tor`.
- **Preserving the App Icon When Forking:** Place your icon at `assets/icon.ico`. The `scripts/ensure_icon.py` helper preserves an existing icon and only generates a fallback if missing so GitHub Actions builds do not fail.
- **GitHub Actions Permissions:** When building on a new repository, enable **Read and write permissions** under `Settings → Actions → General → Workflow permissions`.

---

<a id="chinese"></a>

## 简体中文

**ProxyNet** 是一款专为 **Windows 10 和 11（64 位）** 打造的轻量级桌面代理与全局隧道管理工具，基于 **sing-box** 内核构建。软件开箱即用，无需手动输入 PowerShell 命令或进行复杂的网络配置，即可稳定接管系统流量。

### 核心功能

- **手动代理（主仪表盘）：** 支持 `HTTP/HTTPS` 和 `SOCKS5` 协议（可自定义本地或远程代理地址，例如 `HTTP://192.168.1.102:8080`）。
- **内置服务页面（WARP / Tor / Psiphon）：** 无需修改已保存的手动代理配置，即可直接通过 Cloudflare、Tor 或 Psiphon（赛风）连接网络。
- **免 PowerShell 配置（自动防火墙）：** 默认启用 `stack: gvisor`，避免 Windows 公用网络（Public）防火墙静默拦截 TCP 流量；并在安装时及每次连接前自动静默添加入站放行规则（`profile=any`），绿色便携版同样适用。
- **5 级自动自愈回退：** 当 `WinTUN` 虚拟网卡冲突或缺少管理员权限时，程序会自动按顺序尝试 `TUN (gvisor)`、`TUN (mixed)`、安全模式（跳过异常规则集），并最终回退至 **Windows 系统代理（System Proxy）**。
- **优雅退出与真实就绪检测：** 通过 `CTRL_C_EVENT` 优雅关闭 `sing-box`，防止残留异常的 `sing-tun Tunnel` 虚拟网卡；并在确认核心与 TUN 真实启动后再显示已连接。
- **无限自动重连与真实流量监控（Traffic Watchdog）：** 同时检测内核存活、上游代理端口以及实际网络连通性。当连接中断或出现“已连接但无流量”的假死状态时，会自动无限次重试，直至恢复或手动取消。
- **开机自启动：** 通过 Windows 任务计划程序（`/RL HIGHEST`）安全注册，避免 UAC 拦截，并支持启动后自动连接。
- **系统托盘快捷控制：** 支持在 Windows 右下角托盘直接进行快速连接/断开、查看实时状态、刷新 IP 与国家、开关 `Kill Switch` 及开机自启。
- **自动识别 IP 归属地与 SVG 国旗：** 连接成功后自动显示出口公网 IP、国家、城市与延迟，并内置彩色 **SVG 国旗**（完美兼容 Windows 10）。
- **智能分流与安全保护：** 支持应用绕过（内置运行进程扫描）、伊朗 `GeoIP/GeoSite` 分流、广告拦截（`AdBlock`）、防 DNS 泄漏、**Kill Switch（断网锁）**、防流量回环保护以及冲突 VPN 检测。
- **一键自检与日志诊断：** 一键排查内核文件、防火墙规则、管理员权限、冲突 VPN 及代理连通性，并支持快速复制错误日志。

### 支持的内置服务

| 服务 | 模式与协议 | 内核 / 运行方式 |
| :--- | :--- | :--- |
| **Cloudflare** | `WARP` 与 `Gool`（套娃），支持 `--scan`、自定义 Endpoint 及可选 `WARP+` 密钥 | 内置 `warp-plus.exe` |
| **Cloudflare MASQUE** | Cloudflare HTTP/3 协议，支持附加自定义命令行参数 | 内置 `usque.exe` **或** 本地 `warp-cli` 端口（默认 `40000`） |
| **Tor 网络** | `Snowflake`、`obfs4`、`WebTunnel`、`meek-azure`（自动读取 `pt_config.json`）、直连及自定义网桥 | `Tor Expert Bundle` **或** 本地 Tor Browser 端口（默认 `9150`） |
| **Psiphon（赛风）** | 1) 基于 WARP 的赛风（`--cfon`），支持选择出口国家（免配置）— 2) 独立版赛风 | 方式 1 使用 `warp-plus.exe` / 方式 2 连接本地 `Psiphon3` 端口（默认 `1080`） |

### 下载与安装

请前往本仓库的 **Releases** 页面下载最新版本：

1. **安装版（推荐）：** 运行 `ProxyNet-Setup-v1.3.0-Win64.exe`（安装时自动配置防火墙规则，卸载时自动清理）。
2. **便携版（免安装）：** 解压 `ProxyNet-Portable-v1.3.0-Win64.zip` 后直接运行 `ProxyNet.exe`。

### 使用提示

- **避免 VPN 冲突：** 在 `TUN` 模式下使用 ProxyNet 时，请先关闭其他正在运行的 VPN 客户端（如 Windscribe、WARP、OpenVPN、WireGuard 等）。
- **手动补充内核文件（可选）：** 如果自动构建时未能下载某个可选内核（`warp-plus.exe`、`usque.exe` 或 `Tor Expert Bundle`），可在内置服务页面底部点击 **打开插件目录**（`%APPDATA%\ProxyNet\plugins`），将文件分别放入 `warp-plus`、`usque` 或 `tor` 文件夹中。
- **新建仓库构建说明：** 如需保留自定义图标，请将其放置于 `assets/icon.ico`（`scripts/ensure_icon.py` 会保留已有图标，仅在缺失时生成备用图标）。同时请在 `Settings → Actions → General → Workflow permissions` 中开启 **Read and write permissions**。

---

<div align="center">
  <sub>Built with <a href="https://github.com/SagerNet/sing-box">sing-box</a>, <a href="https://www.wintun.net/">WinTUN</a>, and open-source tunnel integrations (<a href="https://github.com/bepass-org/warp-plus">warp-plus</a>, <a href="https://github.com/Diniboy1123/usque">usque</a>, Tor, Psiphon).</sub>
</div>
