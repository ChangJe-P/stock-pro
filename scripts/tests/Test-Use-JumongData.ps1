<#
.SYNOPSIS
  Use-JumongData.ps1의 안전 검사. Docker·DB·.env·비밀값 없이 실행된다.

.DESCRIPTION
  PowerShell 파싱, 필수 인자·ValidateSet, 양방향 -WhatIf의 대상 프로젝트와 stop → up 순서,
  금지된 삭제/초기화 명령 부재를 검증한다. 외부 테스트 패키지(Pester 등)를 쓰지 않는다.
#>

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$scriptsDir = Split-Path -Parent $PSScriptRoot
$repoRoot   = Split-Path -Parent $scriptsDir
$main       = Join-Path $scriptsDir 'Use-JumongData.ps1'
$guide      = Join-Path $repoRoot 'docs\LOCAL_DATA_ISOLATION.md'

$failures = New-Object System.Collections.Generic.List[string]
function Assert([bool]$Condition, [string]$Name) {
    if ($Condition) { Write-Host "  PASS  $Name" }
    else { Write-Host "  FAIL  $Name"; $script:failures.Add($Name) }
}

Write-Host "Use-JumongData.ps1 안전 검사"

# 1) 스크립트 파일 존재.
Assert (Test-Path -LiteralPath $main) "전환 스크립트 파일이 존재한다"
if (-not (Test-Path -LiteralPath $main)) {
    Write-Host "전환 스크립트가 없어 이후 검사를 건너뜁니다."
    exit 1
}

$content = Get-Content -LiteralPath $main -Raw

# 2) PowerShell 파싱 오류가 없다.
$tokens = $null; $errors = $null
[void][System.Management.Automation.Language.Parser]::ParseFile($main, [ref]$tokens, [ref]$errors)
Assert (($null -eq $errors) -or ($errors.Count -eq 0)) "PowerShell 파싱 오류가 없다"

# 3) 필수 Target 인자와 ValidateSet(legacy, study), -WhatIf 지원.
$cmd = Get-Command -Name $main -CommandType ExternalScript
$targetParam = $cmd.Parameters['Target']
$isMandatory = @($targetParam.Attributes |
    Where-Object { $_ -is [System.Management.Automation.ParameterAttribute] } |
    ForEach-Object { $_.Mandatory }) -contains $true
Assert $isMandatory "Target 인자가 필수다"

$validateSet = $targetParam.Attributes |
    Where-Object { $_ -is [System.Management.Automation.ValidateSetAttribute] } |
    Select-Object -First 1
$validValues = if ($validateSet) { @($validateSet.ValidValues | Sort-Object) } else { @() }
Assert (($validValues -join ',') -eq 'legacy,study') "Target은 legacy/study만 허용한다"
Assert ($cmd.Parameters.ContainsKey('WhatIf')) "-WhatIf를 지원한다(SupportsShouldProcess)"

# 4) 잘못된 대상은 거부된다(ValidateSet 바인딩 오류).
$rejected = $false
try { & $main -Target 'bogus' -WhatIf *>&1 | Out-Null }
catch { $rejected = $true }
Assert $rejected "잘못된 대상(bogus)은 거부된다"

# 5) 금지된 삭제/초기화 명령·문자열 실행이 없다.
$forbidden = @(
    'down -v', 'down --volumes', 'volume rm', 'volume prune', 'system prune',
    'Invoke-Expression', 'DROP ', 'TRUNCATE'
)
foreach ($pat in $forbidden) {
    Assert (-not ($content -match [regex]::Escape($pat))) "금지 명령 '$pat' 이(가) 없다"
}
# compose down(볼륨 삭제 위험 명령) 자체를 호출하지 않는다.
Assert (-not ($content -match 'compose[^\r\n]*\bdown\b')) "docker compose down 을 호출하지 않는다"
# 전환은 stop 과 up -d --build 만 사용한다.
Assert ($content -match '\bstop\b') "stop 명령을 사용한다"
Assert ($content -match "'up',\s*'-d',\s*'--build'") "up -d --build 명령을 배열 인자로 사용한다"

# 7) 누락 볼륨 회귀: 새 (빈) DB를 만드는 up 명령을 안내하지 않는다.
#    실제 up 호출은 변수($targetProject)로만 조립되므로, 리터럴 'stock-pro up'은 어떤 안내에도 없어야 한다.
Assert ($content -match '자동 생성하지 않고 중단') "legacy 볼륨 누락 시 빈 DB 생성 없이 중단한다"
Assert ($content -match '새 DB를 만드는 명령') "legacy 볼륨 누락 안내가 생성 금지를 명시한다"
Assert (-not ($content -match '-p\s+stock-pro\s+up')) "스크립트 안내에 raw 'docker compose -p stock-pro up'(빈 legacy 볼륨 생성)이 없다"
Assert (-not ($content -match '-p\s+stock-pro-study\s+up')) "스크립트 안내에 raw 'docker compose -p stock-pro-study up'이 없다"

# 8) 복구 명령은 실행 위치 독립: stop 안내에 -f(저장소 compose 경로)가 있다.
Assert ($content -match '-p \$targetProject -f') "복구 stop 안내가 -f 로 저장소 compose 파일을 명시한다"

# 9) 성공 문구는 상태 미확인을 밝히고 localhost 호스트를 하드코딩하지 않는다.
Assert (-not ($content -match 'localhost')) "성공/안내 문구에 localhost 호스트를 하드코딩하지 않는다"
Assert ($content -match '상태는 아직 확인하지 않았습니다') "기동 직후 문구가 상태 미확인을 밝힌다"

# 10) 가이드 문서: 누락 볼륨에 새 legacy DB 생성 up 명령이 없다.
Assert (Test-Path -LiteralPath $guide) "로컬 데이터 분리 가이드가 존재한다"
# .md는 BOM이 없어 PS 5.1 Get-Content가 한글을 깨뜨릴 수 있으므로 UTF-8로 명시적으로 읽는다.
$guideContent = [System.IO.File]::ReadAllText($guide, [System.Text.Encoding]::UTF8)
Assert (-not ($guideContent -match '-p\s+stock-pro\s+up')) "가이드: 누락 볼륨에 raw legacy up 생성 명령이 없다"
Assert ($guideContent -match '새로 만드는 명령') "가이드: 누락 볼륨 시 생성 금지를 명시한다"

# 6) 양방향 -WhatIf: Docker 없이 대상 프로젝트와 stop → up 순서를 출력한다.
$studyOut = (& $main -Target 'study' -WhatIf *>&1 | Out-String)
Assert ($studyOut -match 'docker compose -p stock-pro stop') "study 미리보기: stock-pro 를 stop 한다"
Assert ($studyOut -match 'docker compose -p stock-pro-study up -d --build') "study 미리보기: stock-pro-study 를 up 한다"
Assert ($studyOut.IndexOf('stop') -lt $studyOut.IndexOf('up -d --build')) "study 미리보기: stop 이 up 보다 먼저다"
Assert ($studyOut -match '무변경') "study 미리보기: 무변경임을 밝힌다"

$legacyOut = (& $main -Target 'legacy' -WhatIf *>&1 | Out-String)
Assert ($legacyOut -match 'docker compose -p stock-pro-study stop') "legacy 미리보기: stock-pro-study 를 stop 한다"
Assert ($legacyOut -match 'docker compose -p stock-pro up -d --build') "legacy 미리보기: stock-pro 를 up 한다"
Assert ($legacyOut.IndexOf('stop') -lt $legacyOut.IndexOf('up -d --build')) "legacy 미리보기: stop 이 up 보다 먼저다"

Write-Host ""
if ($failures.Count -eq 0) {
    Write-Host "모든 검사 통과 ($($cmd.Name))."
    exit 0
}
else {
    Write-Host "$($failures.Count)개 검사 실패."
    exit 1
}
