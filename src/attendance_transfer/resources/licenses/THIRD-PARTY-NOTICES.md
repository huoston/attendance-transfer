# Third-party notices and source availability

The application source is MIT licensed, copyright Dr. Huoston Rodrigues. Original notices are in LICENSE and legacy/v1.3. This distribution does not change the licenses of its dependencies.

PySide6 Essentials, Shiboken6, and the used Qt modules (Core, Gui, Widgets, Svg, Test) are used under LGPL version 3 where applicable. Qt is copyright The Qt Company Ltd. and contributors. The distribution includes the LGPLv3 and GPLv3 license texts and applicable upstream notices. Qt also includes third-party software under its own notices. Review the included Qt notices and upstream license inventory before redistribution.

The portable folder/bundle keeps shared Qt libraries available for replacement with compatible modified versions. No contractual restriction on reverse engineering for debugging such modifications is imposed. On Windows replace compatible libraries within _internal/PySide6; on macOS inspect Contents/Frameworks and reapply your own ad-hoc integrity signature to a locally modified bundle. Source is available from the upstream projects at the exact version 6.12.1:

- PySide/Shiboken: https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.1
- Qt: https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/
- Qt LGPL information: https://doc.qt.io/qt-6/lgpl.html
- Qt third-party licenses: https://doc.qt.io/qt-6/licenses-used-in-qt.html
- Application source and rebuild scripts: https://github.com/huoston/attendance-transfer/tree/feature/attendance-transfer-v2

openpyxl and et-xmlfile use MIT licensing; xlrd uses BSD; olefile uses BSD-2-Clause. Their copyright/license texts are copied from the installed distributions. The Python runtime uses the PSF license and included third-party notices; Python-LICENSE.txt is the upstream CPython 3.13.5 LICENSE, from https://github.com/python/cpython/blob/v3.13.5/LICENSE, rather than an arbitrary environment-level license. The complete upstream runtime notice inventory is included as Python-third-party-notices.html. PyInstaller uses GPL with a bootloader exception permitting distribution of the bundled application under its own compatible license; its license is also included for transparency. See https://pyinstaller.org/en/stable/license.html.

xlwt, xlutils, pandas, pytest, pytest-qt, and Pillow are development/testing tools, not runtime requirements. See the environment dependency manifest for their licenses. The application excludes pandas/numpy and browser engine modules from packaging. The build process copies the installed dependency versions and license files into resources/licenses. A complete legal compliance review by the distributor remains appropriate before public production redistribution.
