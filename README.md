# 🔷 WindowSmith

**Build • Design • Create**

WindowSmith is a visual Python GUI builder designed to simplify the creation of modern desktop applications.

It provides a visual environment for designing interfaces, working with CustomTkinter, managing projects, and generating Python application code.

This repository provides two ways to use WindowSmith:

1. Download and run the prebuilt Windows executable.
2. Download the build files and build the application yourself.

---

## 📦 Repository Structure

```text
window_smite/
│
├── README.md
├── LICENSE
├── Windowsmith.exe
│
└── windowsmith_build _files/
    │
    ├── windowsmith_app.py
    ├── windowsmith_local.py
    ├── windowsmith.spec
    ├── windowsmith.ico
    ├── build_windows.bat
    ├── build.sh
    ├── requirements-build.txt
    │
    ├── scripts/
    ├── tests/
    └── .github/
        └── workflows/
```

---

## 🚀 1. Download and Run

The easiest way to use WindowSmith is to download the prebuilt executable.

**Windowsmith.exe**

1. Download `Windowsmith.exe` from this repository.
2. Run the executable.
3. Wait for the application to start.
4. Follow the application's startup instructions.

No separate Python installation is required to run the standalone version.

---

## 🛠️ 2. Build from Source

If you prefer to build WindowSmith yourself or modify its source files, use the files provided in:

`windowsmith_build _files/`

### Requirements

- Windows 10 or later.
- 64-bit Python 3.10–3.13.
- Tcl/Tk support.
- Internet connection for installing build dependencies.

Download Python:

https://www.python.org/downloads/

During Python installation, make sure to enable:
- Add Python to PATH.
- Tcl/Tk and IDLE.

### Build Instructions

**Step 1 — Clone the repository**

```bash
git clone https://github.com/yhyyhmldar8-prog/window_smite.git
```

**Step 2 — Enter the build files directory**

```powershell
cd "window_smite/windowsmith_build _files"
```

**Step 3 — Run the build script**

```powershell
.\build_windows.bat
```

The build script automatically:

- Creates a dedicated Python virtual environment.
- Installs the required dependencies.
- Checks Tcl/Tk availability.
- Builds the one-file executable.
- Builds the one-folder fallback version.
- Runs automated self-tests and smoke tests.

### Build Outputs

```text
windowsmith_build _files/
│
└── dist/
    ├── Windowsmith.exe
    │
    └── Windowsmith/
        └── Windowsmith.exe
```

---

## ✨ Features

- Visual GUI building.
- CustomTkinter support.
- Python code generation.
- Project management.
- Reusable components.
- Theme management.
- Local application execution.
- AI provider integration.
- Multi-window support.
- Persian and English localization.
- Windows executable export.

---

## 🎨 Application Icon

WindowSmith includes a custom Windows application icon.

The icon file is located in the build directory:

```text
windowsmith.ico
```

The Windows build script automatically configures the icon when building the executable.

You can replace this file with your own ICO image to customize the application branding.

---

## 🧪 Testing

The build package includes automated tests and runtime checks.

Run the standalone self-test:

```powershell
.\dist\Windowsmith.exe --selftest
```

Run the smoke test:

```powershell
python scripts\smoke_test.py dist\Windowsmith.exe
```

---

## ⚠️ Important Notes

- The standalone executable is intended for Windows.
- Building from source requires a compatible Python installation.
- Additional Python packages used by generated applications may need to be installed separately.
- Online AI providers and external services require an internet connection.
- The one-file executable may take a few seconds to start because it extracts its bundled runtime.

---

## 📜 License

WindowSmith is distributed under the MIT License.

See [LICENSE](LICENSE) for details.

---

## 💙 WindowSmith

**Build • Design • Create**

A visual environment for turning ideas into desktop applications.

If you find WindowSmith useful, consider starring this repository ⭐

[GitHub Repository](https://github.com/yhyyhmldar8-prog/window_smite)