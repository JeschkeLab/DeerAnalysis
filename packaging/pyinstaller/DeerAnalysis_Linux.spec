import os
ROOT = os.path.normpath(os.path.join(SPECPATH, '..', '..'))

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

datas = [(os.path.join(ROOT, 'src/deeranalysis/assets'), 'deeranalysis/assets')]
datas += [(os.path.join(ROOT, 'src/deeranalysis/pages'), 'deeranalysis/pages')]  # Add pages folder
datas += [(os.path.join(ROOT, 'src/deeranalysis/components'), 'deeranalysis/components')]  # Add pages folder

datas += collect_data_files('dash_iconify')
datas += collect_data_files('dash_mantine_components')
datas += collect_data_files('dash_ag_grid')
datas += collect_data_files('deerlab')  # Collect deerlab data files
datas += copy_metadata('deeranalysis')
datas += copy_metadata('deerlab')



# Collect all submodules from deeranalysis package
hiddenimports = ['dash_iconify', 'deerlab', 'pyepr', 'dash_ag_grid']
hiddenimports += collect_submodules('deeranalysis')
hiddenimports += collect_submodules('deerlab')  # Properly collect all deerlab submodules

excludes = [
#    'webview.platforms.gtk',
    'webview.platforms.qt',
    'webview.platforms.cef',
    # Exclude unused GUI frameworks
    'PyQt5',
    'PyQt6',
    'PySide2',
    'PySide6',
#    'gi',
    'cefpython3',
    'tkinter',
    'pytest',
    '_pytest',
#    'numba',
#    'llvmlite',
]

a = Analysis(
    [os.path.join(ROOT, 'src/deeranalysis/main.py')],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
# Leave out large files which the app does not use: source maps, the development version of Dash's JavaScript,
# Plotly's Jupyter widget, and a second copy of ONNX Runtime (the Python module contains its own)
unused_data = ('.map', 'dash_renderer.dev.js', 'widgetbundle.js')
unused_libraries = ('libonnxruntime.', 'onnxruntime.dll')
a.datas = [d for d in a.datas if not d[0].endswith(unused_data)]
a.datas = [d for d in a.datas if not os.path.basename(d[0]).startswith(unused_libraries)]
a.binaries = [b for b in a.binaries if not os.path.basename(b[0]).startswith(unused_libraries)]

pyz = PYZ(a.pure)

splash = Splash(
    os.path.join(ROOT, 'src/deeranalysis/assets/splash.png'),
    binaries=a.binaries,
    datas=a.datas,
    text_pos=None,
    minify_script=True,
    always_on_top=True,
)

exe = EXE(
    pyz,
    a.scripts,
    splash,
    splash.binaries,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='DeerAnalysis 2026',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    exclude_binaries=False,  # Must be False for one-file
    icon=os.path.join(ROOT, 'src/deeranalysis/assets/favicon.ico'),  # Add this line
)

