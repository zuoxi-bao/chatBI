# 建立到云端 MySQL 的 SSH 隧道（本地 13306 -> 云端 127.0.0.1:3306）
# 用法： powershell -File deploy\tunnel.ps1
# 说明： MySQL 只绑定云端回环，公网不可见，必须经此隧道访问。

$Server = "120.26.140.207"
$Key    = "$env:USERPROFILE\.ssh\id_ecs_tunnel"
$Local  = 13306
$Remote = 3306

Write-Host "建立隧道 127.0.0.1:$Local -> ${Server}:127.0.0.1:$Remote"
Write-Host "保持此窗口开启；关闭窗口即断开隧道。"

ssh -i $Key -N `
    -o ExitOnForwardFailure=yes `
    -o ServerAliveInterval=30 `
    -o ServerAliveCountMax=3 `
    -o StrictHostKeyChecking=accept-new `
    -L "${Local}:127.0.0.1:${Remote}" `
    "root@$Server"