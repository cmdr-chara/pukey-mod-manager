@echo off
rem Builds the loader, the core mod and ExampleMod, then copies them where the Mod Manager expects them.
cd /d "%~dp0native"
cargo build --release || exit /b 1
if not exist "%~dp0bin" mkdir "%~dp0bin"
copy /y "target\release\version.dll" "%~dp0bin\version.dll" >nul
copy /y "target\release\BacchusFreeCamRooms.dll" "%~dp0bin\BacchusFreeCamRooms.dll" >nul
echo Built: bin\version.dll and bin\BacchusFreeCamRooms.dll
echo ExampleMod: native\target\release\ExampleMod.dll (with native\example_mod\ExampleMod.manager.json and ExampleMod.png)
