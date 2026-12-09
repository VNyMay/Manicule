@echo off
rem Builds a document. Drag your document .txt onto this file, or run:  build.bat "C:\path\My Document.txt" [--check]
rem The first run installs anything that is missing (Python packages, KaTeX, Mermaid) automatically,
rem and any font the document asks for (font: Lora) is downloaded the first time it is used.
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or newer is required: https://www.python.org/downloads/
  if not defined ESSAY_BUILDER_NO_PAUSE pause
  exit /b 1
)
if "%~1"=="" (
  echo Drag a document .txt file onto build.bat, or run:  build.bat "C:\path\My Document.txt"
  if not defined ESSAY_BUILDER_NO_PAUSE pause
  exit /b 1
)
python "%~dp0engine\build.py" %*
set CODE=%ERRORLEVEL%
if not defined ESSAY_BUILDER_NO_PAUSE pause
exit /b %CODE%
