@echo off
cd /d "C:\Users\Bruno Lira\nexus-valve-hub\frontend"
call npm test > "C:\Users\Bruno Lira\nexus-valve-hub\gate-final-vitest.log" 2>&1
echo EXITCODE=%ERRORLEVEL%>> "C:\Users\Bruno Lira\nexus-valve-hub\gate-final-vitest.log"
call npm run build > "C:\Users\Bruno Lira\nexus-valve-hub\gate-final-build.log" 2>&1
echo EXITCODE=%ERRORLEVEL%>> "C:\Users\Bruno Lira\nexus-valve-hub\gate-final-build.log"
echo DONE> "C:\Users\Bruno Lira\nexus-valve-hub\gate-final-done.txt"
