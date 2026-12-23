@echo off
cd /d "C:\Users\Bruno Lira\nexus-valve-hub\frontend"
call npx vitest run src/lib/dashboardBi408.test.tsx src/lib/dashboardBi4081.test.tsx src/lib/dashboardBiBugfix4083.test.tsx src/lib/dashboardBiEtapa3.test.tsx src/lib/dashboardBiRedesign.test.tsx src/lib/appShellNexus.test.tsx src/lib/designSystem409.test.tsx > "C:\Users\Bruno Lira\nexus-valve-hub\gate-bi-redesign.log" 2>&1
echo EXITCODE=%ERRORLEVEL%>> "C:\Users\Bruno Lira\nexus-valve-hub\gate-bi-redesign.log"
call npm run typecheck > "C:\Users\Bruno Lira\nexus-valve-hub\gate-tsc-redesign.log" 2>&1
echo EXITCODE=%ERRORLEVEL%>> "C:\Users\Bruno Lira\nexus-valve-hub\gate-tsc-redesign.log"
echo DONE> "C:\Users\Bruno Lira\nexus-valve-hub\gate-redesign-done.txt"
