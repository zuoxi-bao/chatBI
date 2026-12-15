# 建立到云端 MySQL 的 SSH 隧道（本地 13306 -> 云端 127.0.0.1:3306）
# 用法： powershell -File deploy\tunnel.ps1
# 说明： MySQL 只绑定云端回环，公网不可见，必须经此隧道访问。

$Server = "120.26.140.207"
$Key    = "$env:USERPROFILE\.ssh\id_ecs_tunnel"
$Local  = 13306
$Remote = 3306

# 用绝对路径：部分终端的 PATH 里没有 ssh，直接写 ssh 会「找不到文件」
$Ssh = "$env:SystemRoot\System32\OpenSSH\ssh.exe"
if (-not (Test-Path -LiteralPath $Ssh)) {
    $cmd = Get-Command ssh -ErrorAction SilentlyContinue
    if ($cmd) { $Ssh = $cmd.Source }
    else { Write-Error "未找到 ssh.exe，请先安装 Windows OpenSSH 客户端"; exit 1 }
}

$exists = Get-NetTCPConnection -LocalPort $Local -State Listen -ErrorAction SilentlyContinue
if ($exists) {
    Write-Host "隧道已在运行（本地 $Local），无需重建。"
    exit 0
}

Write-Host "建立隧道 127.0.0.1:$Local -> ${Server}:127.0.0.1:$Remote"
Write-Host "保持此窗口开启；关闭窗口即断开隧道。"
Write-Host "若连接超时，多半是出口 IP 变了，先跑 deploy\allow_ip.py"

& $Ssh -i $Key -N `
    -o ExitOnForwardFailure=yes `
    -o ServerAliveInterval=30 `
    -o ServerAliveCountMax=3 `
    -o StrictHostKeyChecking=accept-new `
    -L "${Local}:127.0.0.1:${Remote}" `
    "root@$Server"