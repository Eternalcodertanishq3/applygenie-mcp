"""Advanced Anti-Detection, CDP Cloaking & Biometric Kinetic Motion for ApplyGenie.

Provides industry-leading stealth capabilities for browser automation:
1. Deep CDP & DOM Cloaking (conceals navigator.webdriver with native getter, scrubs $cdc_ artifacts,
   reconstructs window.chrome runtime, aligns genuine PluginArray/MimeTypeArray specifications,
   and reconciles Notification permissions).
2. Hardware & WebGL Coherence (spoofs unmasked vendor/renderer to match genuine
   GPU profiles such as NVIDIA GeForce RTX / ANGLE Direct3D11 with extension coverage).
3. Deterministic Fingerprint Protection (provides deterministic, seed-based canvas and audio
   hashing to prevent SwiftShader detection while avoiding erratic noise flags).
4. Biometric Kinetic Motion (cubic Bézier mouse trajectories, continuous cursor tracking,
   Fitts's Law velocity distributions, human-like micro-overshoot, and realistic keystroke dynamics
   with unicode/currency fallback).
5. Challenge Radar (detects and auto-waits for Cloudflare Turnstile, reCAPTCHA,
   hCaptcha, DataDome, and AWS WAF).
"""

import asyncio
import json
import logging
import math
import random
import time
from dataclasses import dataclass
from typing import Any, Optional

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════
# 1. Hardware & Fingerprint Profiles
# ═══════════════════════════════════════════════════════════

@dataclass
class HardwareProfile:
    """Hardware and platform specification for fingerprint coherence."""
    platform: str = "Win32"
    oscpu: str = "Windows NT 10.0; Win64; x64"
    vendor: str = "Google Inc. (NVIDIA)"
    renderer: str = "ANGLE (NVIDIA, NVIDIA GeForce RTX 3080 Direct3D11 vs_5_0 ps_5_0, D3D11)"
    webgl_vendor: str = "WebKit"
    webgl_renderer: str = "WebKit WebGL"
    device_memory: int = 8
    hardware_concurrency: int = 8
    viewport_width: int = 1920
    viewport_height: int = 1080
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )
    languages: tuple[str, ...] = ("en-US", "en")
    canvas_seed: int = 42
    audio_seed: float = 0.0001


DEFAULT_HARDWARE_PROFILE = HardwareProfile()

WINDOWS_INTEL_PROFILE = HardwareProfile(
    platform="Win32",
    oscpu="Windows NT 10.0; Win64; x64",
    vendor="Google Inc. (Intel)",
    renderer="ANGLE (Intel, Intel(R) Iris(R) Xe Graphics Direct3D11 vs_5_0 ps_5_0, D3D11)",
    device_memory=16,
    hardware_concurrency=12,
    canvas_seed=1337,
    audio_seed=0.0002,
)

MACOS_M_SERIES_PROFILE = HardwareProfile(
    platform="MacIntel",
    oscpu="Intel Mac OS X 10_15_7",
    vendor="Google Inc. (Apple)",
    renderer="ANGLE (Apple, Apple M2 Pro, OpenGL 4.1)",
    device_memory=16,
    hardware_concurrency=10,
    user_agent=(
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    canvas_seed=2026,
    audio_seed=0.0003,
)


# ═══════════════════════════════════════════════════════════
# 2. Deep CDP & DOM Cloaking Scripts
# ═══════════════════════════════════════════════════════════

def generate_anti_detection_script(profile: Optional[HardwareProfile] = None) -> str:
    """Generate comprehensive pre-navigation stealth JavaScript payload."""
    p = profile or DEFAULT_HARDWARE_PROFILE
    languages_json = json.dumps(list(p.languages))

    return f"""(() => {{
    // 0. Native function protection (.toString spoofing)
    const nativeToString = Function.prototype.toString;
    const hookedFunctions = new WeakSet();

    function markAsNative(fn, name) {{
        if (typeof fn !== 'function') return fn;
        hookedFunctions.add(fn);
        try {{
            Object.defineProperty(fn, 'name', {{ value: name || fn.name, configurable: true }});
        }} catch (_) {{}}
        return fn;
    }}

    Function.prototype.toString = function() {{
        if (hookedFunctions.has(this)) {{
            return `function ${{this.name || ''}}() {{ [native code] }}`;
        }}
        return nativeToString.apply(this, arguments);
    }};
    markAsNative(Function.prototype.toString, 'toString');

    // 1. Prototype-level navigator.webdriver cloaking (W3C standard: false for genuine browser)
    try {{
        const navProto = Object.getPrototypeOf(navigator);
        delete navigator.webdriver;
        if ('webdriver' in navProto) {{
            delete navProto.webdriver;
        }}
        const webdriverGetter = markAsNative(function webdriver() {{
            return false;
        }}, 'get webdriver');
        Object.defineProperty(navProto, 'webdriver', {{
            get: webdriverGetter,
            set: undefined,
            enumerable: true,
            configurable: true
        }});
    }} catch (e) {{}}

    // 2. Scrub $cdc_ and automation hooks from window and document
    try {{
        const cdcKeys = ['$cdc_asdjflasutopfhvcZLmcfl_', '$chrome_asyncScriptInfo'];
        for (const key of cdcKeys) {{
            try {{ delete window[key]; }} catch (_) {{}}
            try {{ delete document[key]; }} catch (_) {{}}
        }}
        const scrubObj = (obj) => {{
            if (!obj) return;
            for (const k of Object.getOwnPropertyNames(obj)) {{
                if (k.startsWith('$cdc_') || k.startsWith('cdc_') || k.startsWith('__webdriver_') || k.startsWith('__selenium_')) {{
                    try {{ delete obj[k]; }} catch (_) {{}}
                }}
            }}
        }};
        scrubObj(window);
        scrubObj(document);
    }} catch (e) {{}}

    // 3. Realistic window.chrome structure
    try {{
        if (!window.chrome) {{
            window.chrome = {{}};
        }}
        if (!window.chrome.runtime) {{
            window.chrome.runtime = {{
                OnInstalledReason: {{ CHROME_UPDATE: "chrome_update", INSTALL: "install", SHARED_MODULE_UPDATE: "shared_module_update", UPDATE: "update" }},
                OnRestartRequiredReason: {{ APP_UPDATE: "app_update", OS_UPDATE: "os_update", PERIODIC: "periodic" }},
                PlatformArch: {{ ARM: "arm", ARM64: "arm64", MIPS: "mips", MIPS64: "mips64", X86_32: "x86-32", X86_64: "x86-64" }},
                PlatformNaclArch: {{ ARM: "arm", MIPS: "mips", MIPS64: "mips64", X86_32: "x86-32", X86_64: "x86-64" }},
                PlatformOs: {{ ANDROID: "android", CROS: "cros", LINUX: "linux", MAC: "mac", OPENBSD: "openbsd", WIN: "win" }},
                RequestUpdateCheckStatus: {{ NO_UPDATE: "no_update", THROTTLED: "throttled", UPDATE_AVAILABLE: "update_available" }},
                connect: markAsNative(function connect() {{
                    return {{
                        disconnect: markAsNative(function disconnect() {{}}, 'disconnect'),
                        onDisconnect: {{ addListener: markAsNative(function addListener() {{}}, 'addListener') }},
                        onMessage: {{ addListener: markAsNative(function addListener() {{}}, 'addListener') }},
                        postMessage: markAsNative(function postMessage() {{}}, 'postMessage')
                    }};
                }}, 'connect'),
                sendMessage: markAsNative(function sendMessage() {{}}, 'sendMessage')
            }};
        }}
        if (!window.chrome.app) {{
            window.chrome.app = {{
                isInstalled: false,
                InstallState: {{ DISABLED: "disabled", INSTALLED: "installed", NOT_INSTALLED: "not_installed" }},
                RunningState: {{ CANNOT_RUN: "cannot_run", READY_TO_RUN: "ready_to_run", RUNNING: "running" }}
            }};
        }}
        if (!window.chrome.csi) {{
            window.chrome.csi = markAsNative(function csi() {{
                return {{ startE: Date.now(), onloadT: Date.now() + 100, pageT: 100.5, tran: 15 }};
            }}, 'csi');
        }}
        if (!window.chrome.loadTimes) {{
            window.chrome.loadTimes = markAsNative(function loadTimes() {{
                const now = Date.now() / 1000;
                return {{
                    commitLoadTime: now,
                    connectionInfo: "h2",
                    finishDocumentLoadTime: now + 0.1,
                    finishLoadTime: now + 0.2,
                    firstPaintAfterLoadTime: 0,
                    firstPaintTime: now + 0.05,
                    navigationType: "Other",
                    npnNegotiatedProtocol: "h2",
                    requestTime: now - 0.1,
                    startLoadTime: now - 0.1,
                    wasAlternateProtocolAvailable: false,
                    wasFetchedViaSpdy: true,
                    wasNpnNegotiated: true
                }};
            }}, 'loadTimes');
        }}
    }} catch (e) {{}}

    // 4. Realistic Plugins and MimeTypes (non-Array, genuine PluginArray instance)
    try {{
        const navProto = Object.getPrototypeOf(navigator);
        const pluginsData = [
            {{ name: "PDF Viewer", filename: "internal-pdf-viewer", description: "Portable Document Format", mimeTypes: [{{ type: "application/pdf", suffixes: "pdf", description: "Portable Document Format" }}] }},
            {{ name: "Chrome PDF Viewer", filename: "internal-pdf-viewer", description: "Portable Document Format", mimeTypes: [{{ type: "application/pdf", suffixes: "pdf", description: "Portable Document Format" }}] }},
            {{ name: "Chromium PDF Viewer", filename: "internal-pdf-viewer", description: "Portable Document Format", mimeTypes: [{{ type: "application/pdf", suffixes: "pdf", description: "Portable Document Format" }}] }},
            {{ name: "Microsoft Edge PDF Viewer", filename: "internal-pdf-viewer", description: "Portable Document Format", mimeTypes: [{{ type: "application/pdf", suffixes: "pdf", description: "Portable Document Format" }}] }},
            {{ name: "WebKit built-in PDF", filename: "internal-pdf-viewer", description: "Portable Document Format", mimeTypes: [{{ type: "application/pdf", suffixes: "pdf", description: "Portable Document Format" }}] }}
        ];

        const pluginProto = typeof PluginArray !== 'undefined' ? PluginArray.prototype : Object.prototype;
        const mimeProto = typeof MimeTypeArray !== 'undefined' ? MimeTypeArray.prototype : Object.prototype;
        const singlePluginProto = typeof Plugin !== 'undefined' ? Plugin.prototype : Object.prototype;
        const singleMimeProto = typeof MimeType !== 'undefined' ? MimeType.prototype : Object.prototype;

        const pluginList = Object.create(pluginProto);
        const mimeTypeList = Object.create(mimeProto);

        const pluginItems = [];
        const mimeItems = [];

        for (let i = 0; i < pluginsData.length; i++) {{
            const pData = pluginsData[i];
            const pluginObj = Object.create(singlePluginProto);
            Object.defineProperties(pluginObj, {{
                name: {{ value: pData.name, configurable: true, enumerable: true }},
                filename: {{ value: pData.filename, configurable: true, enumerable: true }},
                description: {{ value: pData.description, configurable: true, enumerable: true }},
                length: {{ value: pData.mimeTypes.length, configurable: true, enumerable: true }}
            }});

            for (let j = 0; j < pData.mimeTypes.length; j++) {{
                const m = pData.mimeTypes[j];
                const mimeObj = Object.create(singleMimeProto);
                Object.defineProperties(mimeObj, {{
                    type: {{ value: m.type, configurable: true, enumerable: true }},
                    suffixes: {{ value: m.suffixes, configurable: true, enumerable: true }},
                    description: {{ value: m.description, configurable: true, enumerable: true }},
                    enabledPlugin: {{ value: pluginObj, configurable: true, enumerable: true }}
                }});
                pluginObj[j] = mimeObj;
                mimeItems.push(mimeObj);
                mimeTypeList[mimeItems.length - 1] = mimeObj;
            }}
            pluginItems.push(pluginObj);
            pluginList[i] = pluginObj;
        }}

        Object.defineProperty(pluginList, 'length', {{ value: pluginItems.length, configurable: true }});
        Object.defineProperty(mimeTypeList, 'length', {{ value: mimeItems.length, configurable: true }});

        pluginList.item = markAsNative(function item(index) {{ return this[index] || null; }}, 'item');
        pluginList.namedItem = markAsNative(function namedItem(name) {{
            for (let i = 0; i < this.length; i++) {{
                if (this[i] && this[i].name === name) return this[i];
            }}
            return null;
        }}, 'namedItem');
        pluginList.refresh = markAsNative(function refresh() {{}}, 'refresh');

        mimeTypeList.item = markAsNative(function item(index) {{ return this[index] || null; }}, 'item');
        mimeTypeList.namedItem = markAsNative(function namedItem(name) {{
            for (let i = 0; i < this.length; i++) {{
                if (this[i] && this[i].type === name) return this[i];
            }}
            return null;
        }}, 'namedItem');

        try {{
            pluginList[Symbol.toStringTag] = 'PluginArray';
            mimeTypeList[Symbol.toStringTag] = 'MimeTypeArray';
        }} catch (_) {{}}

        Object.defineProperty(navProto, 'plugins', {{
            get: markAsNative(function plugins() {{ return pluginList; }}, 'get plugins'),
            enumerable: true,
            configurable: true
        }});
        Object.defineProperty(navProto, 'mimeTypes', {{
            get: markAsNative(function mimeTypes() {{ return mimeTypeList; }}, 'get mimeTypes'),
            enumerable: true,
            configurable: true
        }});
    }} catch (e) {{}}

    // 5. Hardware Concurrency, Device Memory, Languages & Platform
    try {{
        const navProto = Object.getPrototypeOf(navigator);
        Object.defineProperty(navProto, 'hardwareConcurrency', {{
            get: markAsNative(function hardwareConcurrency() {{ return {p.hardware_concurrency}; }}, 'get hardwareConcurrency'),
            enumerable: true,
            configurable: true
        }});
        Object.defineProperty(navProto, 'deviceMemory', {{
            get: markAsNative(function deviceMemory() {{ return {p.device_memory}; }}, 'get deviceMemory'),
            enumerable: true,
            configurable: true
        }});
        Object.defineProperty(navProto, 'languages', {{
            get: markAsNative(function languages() {{ return {languages_json}; }}, 'get languages'),
            enumerable: true,
            configurable: true
        }});
        Object.defineProperty(navProto, 'language', {{
            get: markAsNative(function language() {{ return {json.dumps(p.languages[0])}; }}, 'get language'),
            enumerable: true,
            configurable: true
        }});
        Object.defineProperty(navProto, 'platform', {{
            get: markAsNative(function platform() {{ return {json.dumps(p.platform)}; }}, 'get platform'),
            enumerable: true,
            configurable: true
        }});
    }} catch (e) {{}}

    // 6. Permissions & Notification Reconciliation
    try {{
        if (window.Notification) {{
            try {{
                Object.defineProperty(Notification, 'permission', {{
                    get: markAsNative(function permission() {{ return 'default'; }}, 'get permission'),
                    configurable: true,
                    enumerable: true
                }});
            }} catch (_) {{}}
        }}
        if (window.navigator && window.navigator.permissions && window.navigator.permissions.query) {{
            const originalQuery = window.navigator.permissions.query;
            window.navigator.permissions.query = markAsNative(function query(parameters) {{
                if (parameters && parameters.name === 'notifications') {{
                    return Promise.resolve({{
                        state: 'prompt',
                        onchange: null,
                        addEventListener: markAsNative(function addEventListener() {{}}, 'addEventListener'),
                        removeEventListener: markAsNative(function removeEventListener() {{}}, 'removeEventListener'),
                        dispatchEvent: markAsNative(function dispatchEvent() {{ return false; }}, 'dispatchEvent')
                    }});
                }}
                return originalQuery.apply(this, arguments);
            }}, 'query');
        }}
    }} catch (e) {{}}

    // 7. WebGL Unmasked Vendor and Renderer Spoofing + Extensions
    try {{
        const spoofVendor = {json.dumps(p.vendor)};
        const spoofRenderer = {json.dumps(p.renderer)};
        const patchGL = (proto) => {{
            if (proto.getParameter) {{
                const origGetParameter = proto.getParameter;
                proto.getParameter = markAsNative(function getParameter(param) {{
                    if (param === 37445) return spoofVendor; // UNMASKED_VENDOR_WEBGL
                    if (param === 37446) return spoofRenderer; // UNMASKED_RENDERER_WEBGL
                    if (param === 7936) return {json.dumps(p.webgl_vendor)}; // VENDOR
                    if (param === 7937) return {json.dumps(p.webgl_renderer)}; // RENDERER
                    if (param === 3379) return 16384; // MAX_TEXTURE_SIZE
                    if (param === 34076) return 16384; // MAX_CUBE_MAP_TEXTURE_SIZE
                    if (param === 34024) return 16384; // MAX_RENDERBUFFER_SIZE
                    if (param === 34921) return 16; // MAX_VERTEX_ATTRIBS
                    if (param === 36347) return 1024; // MAX_VERTEX_UNIFORM_VECTORS
                    if (param === 36349) return 1024; // MAX_FRAGMENT_UNIFORM_VECTORS
                    if (param === 34047) return 32; // MAX_COMBINED_TEXTURE_IMAGE_UNITS
                    if (param === 34930) return 16; // MAX_TEXTURE_IMAGE_UNITS
                    return origGetParameter.apply(this, arguments);
                }}, 'getParameter');
            }}

            if (proto.getExtension) {{
                const origGetExtension = proto.getExtension;
                proto.getExtension = markAsNative(function getExtension(name) {{
                    if (name === 'WEBGL_debug_renderer_info') {{
                        return {{
                            UNMASKED_VENDOR_WEBGL: 37445,
                            UNMASKED_RENDERER_WEBGL: 37446
                        }};
                    }}
                    return origGetExtension.apply(this, arguments);
                }}, 'getExtension');
            }}

            if (proto.getSupportedExtensions) {{
                const origGetSupportedExtensions = proto.getSupportedExtensions;
                proto.getSupportedExtensions = markAsNative(function getSupportedExtensions() {{
                    const exts = origGetSupportedExtensions.apply(this, arguments) || [];
                    if (!exts.includes('WEBGL_debug_renderer_info')) {{
                        return [...exts, 'WEBGL_debug_renderer_info'];
                    }}
                    return exts;
                }}, 'getSupportedExtensions');
            }}
        }};
        if (typeof WebGLRenderingContext !== 'undefined') {{
            patchGL(WebGLRenderingContext.prototype);
        }}
        if (typeof WebGL2RenderingContext !== 'undefined') {{
            patchGL(WebGL2RenderingContext.prototype);
        }}
    }} catch (e) {{}}

    // 8. Deterministic Canvas Fingerprint Protection
    try {{
        if (typeof CanvasRenderingContext2D !== 'undefined' && CanvasRenderingContext2D.prototype.getImageData) {{
            const origGetImageData = CanvasRenderingContext2D.prototype.getImageData;
            const canvasSeed = {p.canvas_seed};
            CanvasRenderingContext2D.prototype.getImageData = markAsNative(function getImageData(x, y, w, h) {{
                const imgData = origGetImageData.apply(this, arguments);
                const d = imgData.data;
                // Subtle deterministic shift on selected non-transparent pixels based on index and seed
                for (let i = 0; i < d.length; i += 32) {{
                    if (d[i + 3] > 0) {{
                        const hash = ((i * 9301 + canvasSeed * 49297) % 233280);
                        if (hash % 2 === 0) {{
                            d[i] = d[i] ^ 1;
                        }}
                    }}
                }}
                return imgData;
            }}, 'getImageData');
        }}
    }} catch (e) {{}}

    // 9. Deterministic Audio Fingerprint Protection
    try {{
        if (typeof AudioBuffer !== 'undefined' && AudioBuffer.prototype.getChannelData) {{
            const origGetChannelData = AudioBuffer.prototype.getChannelData;
            const audioSeed = {p.audio_seed};
            const patchedBuffers = new WeakSet();
            AudioBuffer.prototype.getChannelData = markAsNative(function getChannelData(channel) {{
                const buf = origGetChannelData.apply(this, arguments);
                // Guard with WeakSet so repeated calls on the same AudioBuffer remain idempotent
                if (!patchedBuffers.has(buf)) {{
                    patchedBuffers.add(buf);
                    for (let i = 0; i < buf.length; i += 64) {{
                        const diff = (((i * 12345 + Math.floor(audioSeed * 1000000)) % 1000) / 10000000);
                        buf[i] = buf[i] + diff;
                    }}
                }}
                return buf;
            }}, 'getChannelData');

            if (AudioBuffer.prototype.copyFromChannel) {{
                AudioBuffer.prototype.copyFromChannel = markAsNative(function copyFromChannel(destination, channelNumber, startInChannel) {{
                    const data = this.getChannelData(channelNumber);
                    const start = startInChannel || 0;
                    for (let i = 0; i < destination.length && (start + i) < data.length; i++) {{
                        destination[i] = data[start + i];
                    }}
                }}, 'copyFromChannel');
            }}
        }}
    }} catch (e) {{}}

    // 10. Screen & Window Geometry Coherence (prevents 0 outerWidth/outerHeight headless detection)
    try {{
        if (typeof window !== 'undefined') {{
            if (!window.outerWidth || window.outerWidth === 0) {{
                Object.defineProperty(window, 'outerWidth', {{
                    get: markAsNative(function outerWidth() {{ return window.innerWidth || {p.viewport_width}; }}, 'get outerWidth'),
                    configurable: true,
                    enumerable: true
                }});
            }}
            if (!window.outerHeight || window.outerHeight === 0) {{
                Object.defineProperty(window, 'outerHeight', {{
                    get: markAsNative(function outerHeight() {{ return (window.innerHeight || {p.viewport_height}) + 88; }}, 'get outerHeight'),
                    configurable: true,
                    enumerable: true
                }});
            }}
        }}
        if (typeof screen !== 'undefined') {{
            const screenProto = Object.getPrototypeOf(screen) || screen;
            Object.defineProperty(screenProto, 'availWidth', {{
                get: markAsNative(function availWidth() {{ return {p.viewport_width}; }}, 'get availWidth'),
                configurable: true,
                enumerable: true
            }});
            Object.defineProperty(screenProto, 'availHeight', {{
                get: markAsNative(function availHeight() {{ return {p.viewport_height} - 40; }}, 'get availHeight'),
                configurable: true,
                enumerable: true
            }});
            Object.defineProperty(screenProto, 'colorDepth', {{
                get: markAsNative(function colorDepth() {{ return 24; }}, 'get colorDepth'),
                configurable: true,
                enumerable: true
            }});
            Object.defineProperty(screenProto, 'pixelDepth', {{
                get: markAsNative(function pixelDepth() {{ return 24; }}, 'get pixelDepth'),
                configurable: true,
                enumerable: true
            }});
        }}
    }} catch (e) {{}}

    // 11. Network Information (navigator.connection)
    try {{
        const navProto = Object.getPrototypeOf(navigator);
        if (!navigator.connection) {{
            const conn = {{
                downlink: 10,
                effectiveType: "4g",
                rtt: 50,
                saveData: false,
                onchange: null,
                addEventListener: markAsNative(function addEventListener() {{}}, 'addEventListener'),
                removeEventListener: markAsNative(function removeEventListener() {{}}, 'removeEventListener'),
                dispatchEvent: markAsNative(function dispatchEvent() {{ return false; }}, 'dispatchEvent')
            }};
            Object.defineProperty(navProto, 'connection', {{
                get: markAsNative(function connection() {{ return conn; }}, 'get connection'),
                configurable: true,
                enumerable: true
            }});
        }}
    }} catch (e) {{}}

    // 12. Touch Points, Vendor, and PDF Viewer Consistency
    try {{
        const navProto = Object.getPrototypeOf(navigator);
        Object.defineProperty(navProto, 'maxTouchPoints', {{
            get: markAsNative(function maxTouchPoints() {{ return 0; }}, 'get maxTouchPoints'),
            configurable: true,
            enumerable: true
        }});
        Object.defineProperty(navProto, 'pdfViewerEnabled', {{
            get: markAsNative(function pdfViewerEnabled() {{ return true; }}, 'get pdfViewerEnabled'),
            configurable: true,
            enumerable: true
        }});
        Object.defineProperty(navProto, 'vendor', {{
            get: markAsNative(function vendor() {{ return "Google Inc."; }}, 'get vendor'),
            configurable: true,
            enumerable: true
        }});
    }} catch (e) {{}}
}})();"""


# Default pre-compiled init script
ANTI_DETECTION_INIT_SCRIPT = generate_anti_detection_script(DEFAULT_HARDWARE_PROFILE)
STEALTH_INIT_SCRIPT = ANTI_DETECTION_INIT_SCRIPT


def inject_anti_detection_scripts(target: Any, profile: Optional[HardwareProfile] = None) -> None:
    """Inject deep anti-detection scripts on a Page or BrowserContext before navigation."""
    script = generate_anti_detection_script(profile) if profile else ANTI_DETECTION_INIT_SCRIPT
    if hasattr(target, "add_init_script"):
        target.add_init_script(script)


def inject_stealth_scripts(target: Any) -> None:
    """Backwards-compatible alias for inject_anti_detection_scripts."""
    if hasattr(target, "add_init_script"):
        target.add_init_script(STEALTH_INIT_SCRIPT)


def get_anti_detection_args() -> list[str]:
    """Chromium startup switches suppressing automation banners and detection surfaces."""
    return [
        "--disable-blink-features=AutomationControlled",
        "--disable-features=TranslateUI,BlinkGenPropertyTrees",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-popup-blocking",
        "--disable-infobars",
        "--disable-dev-shm-usage",
        "--no-sandbox",
        "--disable-setuid-sandbox",
        "--window-size=1920,1080",
    ]


def get_stealth_args() -> list[str]:
    """Backwards-compatible alias for get_anti_detection_args."""
    return get_anti_detection_args()


def get_realistic_user_agent(profile: Optional[HardwareProfile] = None) -> str:
    """Retrieve modern desktop Chrome user agent matching profile."""
    if profile:
        return profile.user_agent
    return DEFAULT_HARDWARE_PROFILE.user_agent


def get_realistic_viewport(profile: Optional[HardwareProfile] = None) -> dict[str, int]:
    """Retrieve default 1080p viewport resolution."""
    if profile:
        return {"width": profile.viewport_width, "height": profile.viewport_height}
    return {"width": DEFAULT_HARDWARE_PROFILE.viewport_width, "height": DEFAULT_HARDWARE_PROFILE.viewport_height}


# ═══════════════════════════════════════════════════════════
# 3. Biometric Kinetic Motion Engine
# ═══════════════════════════════════════════════════════════

# Memory to maintain continuous cursor trajectories between interactions
_last_mouse_positions: dict[int, tuple[float, float]] = {}


def _resolve_page(target: Any) -> Any:
    """Resolve Playwright Page from Page, Frame, or mock target."""
    if target is None:
        return None
    # If target already exposes mouse or keyboard, it is a Page or Page mock
    if hasattr(target, "mouse") or hasattr(target, "keyboard"):
        return target
    # If target is a Playwright Frame, frame.page provides the parent Page
    if hasattr(target, "page"):
        try:
            cand = getattr(target, "page")
            if cand is not None and (hasattr(cand, "mouse") or hasattr(cand, "keyboard")):
                return cand
        except Exception:
            pass
    return target


def generate_bezier_curve(
    start: tuple[float, float],
    end: tuple[float, float],
    steps: int = 25,
    deviation: float = 0.15,
) -> list[tuple[float, float]]:
    """Compute human-like cubic Bézier trajectory with Fitts's Law acceleration and micro-overshoot."""
    x0, y0 = start
    x1, y1 = end
    dx = x1 - x0
    dy = y1 - y0
    dist = math.hypot(dx, dy)

    if dist < 1.0 or steps <= 1:
        return [(round(x1, 2), round(y1, 2))]

    # Perpendicular unit vector for natural hand sway
    nx = -dy / dist
    ny = dx / dist

    dev1 = dist * deviation * random.uniform(-1.0, 1.0)
    dev2 = dist * deviation * random.uniform(-1.0, 1.0)

    # Control points at ~1/3 and ~2/3 of trajectory
    p1 = (x0 + dx * 0.33 + nx * dev1, y0 + dy * 0.33 + ny * dev1)
    p2 = (x0 + dx * 0.66 + nx * dev2, y0 + dy * 0.66 + ny * dev2)

    curve: list[tuple[float, float]] = []

    for i in range(steps + 1):
        t = i / steps
        # Smoothstep ease-in-ease-out velocity distribution (Fitts's Law model)
        u = t * t * (3.0 - 2.0 * t)

        # Cubic Bézier formula
        bx = (
            (1.0 - u) ** 3 * x0
            + 3.0 * (1.0 - u) ** 2 * u * p1[0]
            + 3.0 * (1.0 - u) * u ** 2 * p2[0]
            + u ** 3 * x1
        )
        by = (
            (1.0 - u) ** 3 * y0
            + 3.0 * (1.0 - u) ** 2 * u * p1[1]
            + 3.0 * (1.0 - u) * u ** 2 * p2[1]
            + u ** 3 * y1
        )

        # Micro-jitter along trajectory (< 0.5px)
        jitter_x = random.uniform(-0.4, 0.4) if 0 < i < steps else 0.0
        jitter_y = random.uniform(-0.4, 0.4) if 0 < i < steps else 0.0
        curve.append((round(bx + jitter_x, 2), round(by + jitter_y, 2)))

    # Realistic micro-overshoot and settling for large movements (> 40px)
    # The hand overshoots slightly BEFORE settling onto the target (approach -> overshoot -> settle)
    if dist > 40.0:
        overshoot_mag = random.uniform(2.0, 5.0)
        ux = dx / dist
        uy = dy / dist
        ox = round(x1 + ux * overshoot_mag, 2)
        oy = round(y1 + uy * overshoot_mag, 2)
        curve[-1] = (ox, oy)
        curve.append((round(x1, 2), round(y1, 2)))
    else:
        curve[-1] = (round(x1, 2), round(y1, 2))

    return curve


def human_mouse_move(
    page: Any,
    target_x: float,
    target_y: float,
    start_x: Optional[float] = None,
    start_y: Optional[float] = None,
    steps: int = 25,
) -> None:
    """Move mouse along a human-like cubic Bézier curve with continuous cursor tracking."""
    actual_page = _resolve_page(page)
    if not hasattr(actual_page, "mouse") or not hasattr(actual_page.mouse, "move"):
        return

    page_id = id(actual_page)
    if start_x is not None and start_y is not None:
        sx, sy = max(0.0, float(start_x)), max(0.0, float(start_y))
    elif page_id in _last_mouse_positions:
        sx, sy = _last_mouse_positions[page_id]
    else:
        # Initial position safely within viewport
        sx = max(0.0, target_x - random.uniform(50, 150))
        sy = max(0.0, target_y - random.uniform(50, 150))

    trajectory = generate_bezier_curve((sx, sy), (target_x, target_y), steps=steps)

    for pt in trajectory:
        try:
            actual_page.mouse.move(pt[0], pt[1])
            time.sleep(random.uniform(0.003, 0.009))
        except Exception:
            break

    _last_mouse_positions[page_id] = (round(target_x, 2), round(target_y, 2))


def human_click(
    page: Any,
    selector_or_target: Any,
    button: str = "left",
    delay_click: bool = True,
) -> bool:
    """Click an element using biometric mouse movement, scroll into view, and human dwell timing."""
    try:
        actual_page = _resolve_page(page)
        loc = None
        if isinstance(selector_or_target, str):
            if hasattr(page, "locator"):
                loc = page.locator(selector_or_target).first
        else:
            loc = selector_or_target

        if loc is not None and hasattr(loc, "scroll_into_view_if_needed"):
            try:
                loc.scroll_into_view_if_needed(timeout=2000)
            except Exception:
                pass

        box = None
        if loc is not None and hasattr(loc, "bounding_box"):
            try:
                raw_box = loc.bounding_box(timeout=2000)
                if isinstance(raw_box, dict):
                    w = raw_box.get("width")
                    h = raw_box.get("height")
                    if isinstance(w, (int, float)) and isinstance(h, (int, float)) and w > 0 and h > 0:
                        box = raw_box
            except Exception:
                box = None

        if box is not None:
            target_x = box.get("x", 0.0) + box["width"] * random.uniform(0.25, 0.75)
            target_y = box.get("y", 0.0) + box["height"] * random.uniform(0.25, 0.75)
            human_mouse_move(actual_page, target_x, target_y)
            if delay_click:
                time.sleep(random.uniform(0.04, 0.10))
            if hasattr(actual_page, "mouse") and hasattr(actual_page.mouse, "down") and hasattr(actual_page.mouse, "up"):
                actual_page.mouse.down(button=button)
                time.sleep(random.uniform(0.05, 0.12))  # Human dwell time
                actual_page.mouse.up(button=button)
                return True

        # Fallback to direct Playwright click
        if loc is not None and hasattr(loc, "click"):
            loc.click(button=button)
            return True
        elif hasattr(actual_page, "click") and isinstance(selector_or_target, str):
            actual_page.click(selector_or_target, button=button)
            return True
        return False
    except Exception as e:
        logger.error(f"Error in human_click: {e}")
        return False


def human_type(
    page: Any,
    selector_or_target: Any,
    text: str,
    dwell_range: tuple[float, float] = (0.04, 0.09),
    flight_range: tuple[float, float] = (0.05, 0.14),
    clear_first: bool = True,
) -> bool:
    """Type text with realistic keystroke dynamics, dwell times, and robust unicode/currency fallback."""
    try:
        actual_page = _resolve_page(page)
        loc = None
        if isinstance(selector_or_target, str):
            if hasattr(page, "locator"):
                loc = page.locator(selector_or_target).first
        else:
            loc = selector_or_target

        if loc is not None and hasattr(loc, "focus"):
            try:
                loc.focus()
            except Exception:
                pass
        elif hasattr(actual_page, "focus") and isinstance(selector_or_target, str):
            try:
                actual_page.focus(selector_or_target)
            except Exception:
                pass

        if clear_first:
            try:
                if loc is not None and hasattr(loc, "fill"):
                    loc.fill("")
                elif hasattr(actual_page, "fill") and isinstance(selector_or_target, str):
                    actual_page.fill(selector_or_target, "")
            except Exception:
                pass

        if hasattr(actual_page, "keyboard") and hasattr(actual_page.keyboard, "down") and hasattr(actual_page.keyboard, "up"):
            for char in text:
                # Inter-word or punctuation hesitation
                if char.isupper() or char in "@#!$%^&*()_+{}[]:;\"'<>?,./":
                    time.sleep(random.uniform(0.08, 0.18))
                elif char == " ":
                    time.sleep(random.uniform(0.06, 0.12))

                dwell = random.uniform(*dwell_range)
                try:
                    actual_page.keyboard.down(char)
                    time.sleep(dwell)
                    actual_page.keyboard.up(char)
                except Exception:
                    # Fallback for unicode, currency symbols (e.g. ₹), emojis, or non-physical keys
                    if hasattr(actual_page.keyboard, "insert_text"):
                        actual_page.keyboard.insert_text(char)
                        time.sleep(dwell)
                    elif hasattr(actual_page.keyboard, "type"):
                        actual_page.keyboard.type(char)

                flight = random.uniform(*flight_range)
                time.sleep(flight)
            return True
        else:
            # Fallback for environments without direct keyboard
            if loc is not None and hasattr(loc, "type"):
                loc.type(text, delay=int(random.uniform(50, 100)))
            elif loc is not None and hasattr(loc, "fill"):
                loc.fill(text)
            elif hasattr(actual_page, "fill") and isinstance(selector_or_target, str):
                actual_page.fill(selector_or_target, text)
            return True
    except Exception as e:
        logger.error(f"Error in human_type: {e}")
        return False


def human_delay(min_seconds: float = 1.0, max_seconds: float = 3.0) -> None:
    """Standard blocking human delay."""
    time.sleep(random.uniform(min_seconds, max_seconds))


async def async_human_delay(min_seconds: float = 1.0, max_seconds: float = 3.0) -> None:
    """Non-blocking human delay using asyncio.sleep."""
    await asyncio.sleep(random.uniform(min_seconds, max_seconds))


def human_type_delay() -> float:
    """Random keystroke delay in seconds."""
    return random.uniform(0.05, 0.15)


# ═══════════════════════════════════════════════════════════
# 4. Challenge Radar
# ═══════════════════════════════════════════════════════════

@dataclass
class ChallengeStatus:
    """Status report on bot challenge detection and background resolution."""
    detected: bool
    challenge_type: Optional[str] = None
    selector: Optional[str] = None
    resolved: bool = False
    message: str = ""


CHALLENGE_SELECTORS: dict[str, list[str]] = {
    "cloudflare_turnstile": [
        "iframe[src*='challenges.cloudflare.com']",
        "iframe[src*='turnstile']",
        ".cf-turnstile",
        "#cf-turnstile",
        "div[data-sitekey][class*='turnstile']",
        ".cf-turnstile-wrapper",
        "div[id*='turnstile']",
    ],
    "cloudflare_interstitial": [
        "div#challenge-running",
        "div#challenge-stage",
        "div.cf-browser-verification",
        "div#challenge-error-title",
    ],
    "recaptcha": [
        "iframe[src*='recaptcha/api2']",
        "iframe[src*='recaptcha/enterprise']",
        "iframe[src*='google.com/recaptcha']",
        ".g-recaptcha",
        "#g-recaptcha-response",
        "div.grecaptcha-badge",
    ],
    "hcaptcha": [
        "iframe[src*='hcaptcha.com']",
        ".h-captcha",
        "textarea[name='h-captcha-response']",
        "div[data-sitekey][class*='h-captcha']",
    ],
    "datadome": [
        "iframe[src*='datadome']",
        "#datadome",
        "div[id*='datadome']",
        "iframe[src*='geo.captcha-delivery.com']",
    ],
    "aws_waf": [
        "iframe[src*='awswaf']",
        "#aws-waf-captcha",
        "#waf-captcha",
        "div[id*='aws-waf']",
    ],
    "akamai": [
        "iframe[src*='akamai']",
        "#ak-challenge",
        ".sec-challenge",
    ],
    "perimeterx": [
        "div[id*='px-captcha']",
        "#px-captcha-wrapper",
        "div[id^='px-']",
    ],
    "kasada": [
        "#k-act",
        "div[id^='kasada']",
        "iframe[src*='k-act']",
    ],
    "arkoselabs": [
        "iframe[src*='arkoselabs']",
        "iframe[src*='funcaptcha']",
        "#fc-iframe-wrap",
    ],
}


def detect_challenge(page: Any) -> ChallengeStatus:
    """Detect presence of Cloudflare Turnstile/Interstitial, reCAPTCHA, hCaptcha, DataDome, AWS WAF, etc."""
    try:
        # 1. Selector-based detection
        for ctype, selectors in CHALLENGE_SELECTORS.items():
            for selector in selectors:
                try:
                    if hasattr(page, "locator"):
                        loc = page.locator(selector)
                        if hasattr(loc, "count") and loc.count() > 0:
                            resolved = False
                            # Check if challenge token was already issued
                            if ctype == "cloudflare_turnstile":
                                token_loc = page.locator("input[name='cf-turnstile-response']")
                                if token_loc.count() > 0:
                                    val = token_loc.first.input_value() if hasattr(token_loc.first, "input_value") else ""
                                    if val and len(val.strip()) > 10:
                                        resolved = True
                            elif ctype == "recaptcha":
                                token_loc = page.locator("#g-recaptcha-response, textarea[name='g-recaptcha-response']")
                                if token_loc.count() > 0:
                                    val = token_loc.first.input_value() if hasattr(token_loc.first, "input_value") else ""
                                    if val and len(val.strip()) > 10:
                                        resolved = True
                            elif ctype == "hcaptcha":
                                token_loc = page.locator("textarea[name='h-captcha-response']")
                                if token_loc.count() > 0:
                                    val = token_loc.first.input_value() if hasattr(token_loc.first, "input_value") else ""
                                    if val and len(val.strip()) > 10:
                                        resolved = True

                            return ChallengeStatus(
                                detected=True,
                                challenge_type=ctype,
                                selector=selector,
                                resolved=resolved,
                                message=f"Detected {ctype} (resolved={resolved})",
                            )
                except Exception:
                    continue

        # 2. Page title interstitial heuristic (e.g. Cloudflare "Just a moment...")
        if hasattr(page, "title"):
            try:
                title = page.title() or ""
                if any(phrase in title for phrase in ("Just a moment...", "Attention Required! | Cloudflare", "Security Check")):
                    return ChallengeStatus(
                        detected=True,
                        challenge_type="cloudflare_interstitial",
                        selector=None,
                        resolved=False,
                        message=f"Detected cloudflare_interstitial via title: '{title}'",
                    )
            except Exception:
                pass

        return ChallengeStatus(detected=False, resolved=True, message="No active challenge detected.")
    except Exception as e:
        logger.error(f"Error detecting challenge: {e}")
        return ChallengeStatus(detected=False, resolved=True, message=f"Error checking challenge: {e}")


def wait_for_challenge_resolution(
    page: Any,
    timeout: float = 12.0,
    poll_interval: float = 0.5,
) -> ChallengeStatus:
    """Poll for background challenge resolution (e.g. Turnstile auto-clearing under stealth)."""
    initial = detect_challenge(page)
    if not initial.detected or initial.resolved:
        return initial

    start = time.time()
    while time.time() - start < timeout:
        time.sleep(poll_interval)
        current = detect_challenge(page)
        if not current.detected or current.resolved:
            return ChallengeStatus(
                detected=True,
                challenge_type=initial.challenge_type,
                selector=initial.selector,
                resolved=True,
                message=f"{initial.challenge_type} successfully resolved automatically.",
            )

    return ChallengeStatus(
        detected=True,
        challenge_type=initial.challenge_type,
        selector=initial.selector,
        resolved=False,
        message=f"{initial.challenge_type} detected but unresolved after {timeout}s (requires user/puzzle solve).",
    )


def detect_captcha(page: Any) -> bool:
    """Legacy boolean captcha detection for backwards compatibility."""
    return detect_challenge(page).detected


def dismiss_cookie_banner(page: Any) -> bool:
    """Automatically dismiss common GDPR/CCPA cookie consent banners."""
    try:
        selectors = [
            "button:has-text('Accept All')",
            "button:has-text('Accept Cookies')",
            "button:has-text('Accept all cookies')",
            "button:has-text('I Accept')",
            "button:has-text('Got it')",
            "button:has-text('Agree')",
            "button:has-text('Allow all')",
            "button:has-text('Allow all cookies')",
            "#onetrust-accept-btn-handler",
            ".cookie-accept-all",
            "button[id*='cookie-accept']",
            "button[class*='cookie-consent-accept']",
        ]
        for selector in selectors:
            if hasattr(page, "locator"):
                loc = page.locator(selector)
                if hasattr(loc, "count") and loc.count() > 0:
                    target_btn = loc.first
                    if hasattr(target_btn, "is_visible") and target_btn.is_visible():
                        target_btn.click()
                        human_delay(0.5, 1.0)
                        return True
        return False
    except Exception as e:
        logger.error(f"Error dismissing cookie banner: {e}")
        return False
