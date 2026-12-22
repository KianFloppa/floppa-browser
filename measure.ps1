(Start-Process stage/FloppaBrowserSetup.exe /S -PassThru).WaitForExit(240000)
$app="$env:LOCALAPPDATA\Floppa Browser\Application"; $upd="$env:LOCALAPPDATA\FloppaBrowserUpdater"
"== disk"; foreach($d in $app,$upd){ "{0:N0} MB {1}" -f ((gci $d -Recurse -File | measure Length -Sum).Sum/1MB),$d }
gci $app -Recurse -File | sort Length -Desc | select -First 14 | % { "{0,8:N1} MB {1}" -f ($_.Length/1MB),$_.FullName.Substring($app.Length) }
function mem($t){ "== $t"; $p=Get-CimInstance Win32_Process | ? ExecutablePath -like '*Floppa*'
 $s=0; foreach($x in $p){ $w=(Get-CimInstance Win32_PerfFormattedData_PerfProc_Process -Filter "IDProcess=$($x.ProcessId)").WorkingSetPrivate/1MB; $s+=$w; $k= if($x.CommandLine -match '--type=(\S+)'){$Matches[1]}else{'main'}; if($x.CommandLine -match 'utility-sub-type=(\S+)'){$k+=' '+$Matches[1]}; if($x.CommandLine -match 'extension-process'){$k+=' EXTENSION'}; "{0,7:N1} MB {1} {2}" -f $w,$x.Name,$k }; "total {0:N1} MB, {1} processes" -f $s,$p.Count }
mem 'tray only'
$prof="$env:RUNNER_TEMP\p1"
Start-Process "$app\chrome.exe" "--user-data-dir=$prof"; Start-Sleep 25; mem 'browser, new tab, 25 s'; Start-Sleep 60; mem 'browser, new tab, 85 s'
Get-Process chrome -ea 0 | ? Path -like '*Floppa*' | Stop-Process -Force; Start-Sleep 3
Start-Process "$app\chrome.exe" "--user-data-dir=$env:RUNNER_TEMP\p2 --disable-extensions"; Start-Sleep 85; mem 'without extensions, 85 s'
Get-Process chrome -ea 0 | ? Path -like '*Floppa*' | Stop-Process -Force; Start-Sleep 3
"== services registered"; Get-Service | ? Name -match 'floppa|chromium|elevation' | % Name
gci $app -Recurse -Include elevation_service.exe,elevated_tracing_service.exe | Remove-Item -Force
Start-Process "$app\chrome.exe" "--user-data-dir=$env:RUNNER_TEMP\p3 --headless=new --screenshot=$env:RUNNER_TEMP\x.png https://example.com"; Start-Sleep 15
"without services: " + (Get-Item "$env:RUNNER_TEMP\x.png" -ea 0).Length
exit 0
