@echo off
if exist "%USERPROFILE%\.pasal-sathi\sharing\url.txt" (
  type nul > "%USERPROFILE%\.pasal-sathi\sharing\stop"
)
