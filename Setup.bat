@echo off
rem Opens the setup window: choose your ROM and .obb, it builds dist\DragonQuestIV.exe (see README.md).
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw -3 -m installer.gui %* & exit /b 0)
where pythonw >nul 2>nul && (start "" pythonw -m installer.gui %* & exit /b 0)
echo The setup window needs Python 3 (python.org, with the "tcl/tk and IDLE" option ticked).
echo Without it, build with build.bat.
pause
