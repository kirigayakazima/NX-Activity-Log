@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2019\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
cd /d D:\CodePackage\swtich\tools\wpd
cl /nologo /W3 /EHsc /DUNICODE /D_UNICODE wtool.cpp /link PortableDeviceGuids.lib ole32.lib
echo EXITCODE=%ERRORLEVEL%
