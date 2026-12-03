<#
.SYNOPSIS
  주몽 로컬 데이터 환경을 기존 검증(legacy)과 학습(study) 사이에서 안전하게 전환한다.

.DESCRIPTION
  하나의 docker-compose.yml을 서로 다른 Compose 프로젝트 이름으로 실행해 PostgreSQL
  named volume을 분리한다. 두 환경은 같은 .env·호스트 포트·Google OAuth callback을 쓰므로
  동시에 기동하지 않는다. 전환은 "대상이 아닌 프로젝트 stop → 대상 프로젝트 up -d --build"만
  수행하며, 볼륨·데이터 삭제나 초기화 계열 명령(볼륨 제거 플래그, 볼륨 제거, 시스템 정리, SQL 삭제·비우기)은
  일절 쓰지 않는다.

  - legacy: 기존 검증 기록이 있는 프로젝트 stock-pro
  - study : 깨끗한 학습용 프로젝트 stock-pro-study

  legacy로 전환할 때는 기존 stock-pro의 postgres-data 볼륨이 Docker 레이블로 실제 존재하는지
  확인하고, 없으면 빈 기존 DB를 만들지 않고 안전하게 중단한다.

.PARAMETER Target
  필수. 'legacy' 또는 'study'.

.PARAMETER WhatIf
  Docker·DB·.env를 전혀 호출하지 않는 무변경 미리보기. 어떤 프로젝트를 stop/up 할지만 보여 준다.

.EXAMPLE
  powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target study -WhatIf
.EXAMPLE
  powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target study
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('legacy', 'study')]
    [string]$Target
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

# 고정된 두 Compose 프로젝트 이름만 사용한다(임의 입력·문자열 조립 금지).
$LegacyProject = 'stock-pro'
$StudyProject  = 'stock-pro-study'

if ($Target -eq 'legacy') {
    $targetProject = $LegacyProject
    $sourceProject = $StudyProject
}
else {
    $targetProject = $StudyProject
    $sourceProject = $LegacyProject
}

# 저장소 루트(스크립트는 <repo>/scripts/ 안에 있다)와 compose·.env 경로.
$repoRoot    = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $repoRoot 'docker-compose.yml'
$envFile     = Join-Path $repoRoot '.env'

function Write-Info([string]$Message) { Write-Host $Message }

# --- 미리보기(-WhatIf): Docker·.env·DB·볼륨을 전혀 건드리지 않는다 --------------
if ($WhatIfPreference) {
    Write-Info "[미리보기] 대상(Target): $Target"
    Write-Info "[미리보기] 1) 중지할 프로젝트: docker compose -p $sourceProject stop"
    Write-Info "[미리보기] 2) 기동할 프로젝트: docker compose -p $targetProject up -d --build"
    Write-Info "[미리보기] Docker·DB·볼륨·.env를 변경하지 않았습니다(미리보기, 무변경)."
    return
}

# --- 실제 전환: 사전 검사 -------------------------------------------------------
# 1) docker CLI 존재.
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "docker 명령을 찾을 수 없습니다. Docker Desktop을 설치·실행한 뒤 다시 시도하세요. 기존 DB는 변경하지 않았습니다."
}

# 2) compose 파일과 .env 존재(.env는 존재만 확인하고 내용·값·길이는 읽지 않는다).
if (-not (Test-Path -LiteralPath $composeFile)) {
    throw "docker-compose.yml을 찾을 수 없습니다: $composeFile. 기존 DB는 변경하지 않았습니다."
}
if (-not (Test-Path -LiteralPath $envFile)) {
    throw ".env 파일이 없습니다(존재만 확인, 내용은 읽지 않음). 기존 DB는 변경하지 않았습니다."
}

# 3) docker compose(Compose v2) 사용 가능.
$null = & docker compose version 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "docker compose(Compose v2)를 사용할 수 없습니다. Docker Desktop 상태를 확인하세요. 기존 DB는 변경하지 않았습니다."
}

# 4) legacy 대상이면 기존 볼륨을 레이블로 확인한다. 없으면 빈 기존 DB를 만들지 않고 중단한다.
if ($Target -eq 'legacy') {
    $volArgs = @(
        'volume', 'ls',
        '--filter', 'label=com.docker.compose.project=stock-pro',
        '--filter', 'label=com.docker.compose.volume=postgres-data',
        '--format', '{{.Name}}'
    )
    $existingVolumes = & docker @volArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Docker 엔진에 접근할 수 없어 기존 볼륨을 확인하지 못했습니다. Docker Desktop이 실행 중인지 확인하세요. 기존 DB는 변경하지 않았습니다."
    }
    if (-not $existingVolumes) {
        # 데이터 보존이 목적이므로 '빈 볼륨을 만드는' up 명령을 안내하지 않는다. 확인만 안내한다.
        throw @"
기존 'stock-pro'의 postgres-data 볼륨을 레이블로 찾을 수 없습니다. 빈 기존 DB를 자동 생성하지 않고 중단합니다.
새 DB를 만드는 명령(up 등)을 실행하지 마세요. 빈 볼륨이 생기면 과거 기록이 복구된 것으로 오해할 수 있습니다.
다음을 점검하세요(데이터를 만들거나 바꾸지 않습니다):
  - 볼륨 이름 확인: docker volume ls --filter "label=com.docker.compose.project=stock-pro"
  - 다른 Docker 컨텍스트/엔진을 쓰고 있지 않은지, 백업이 있는지 확인
기존 볼륨이 확인되기 전에는 전환을 다시 시도하지 마세요. 이 스크립트는 기존 DB를 변경하지 않았습니다.
"@
    }
}

# --- 실제 전환: 대상 외 프로젝트 stop → 대상 프로젝트 up -d --build --------------
# 볼륨 제거·시스템 정리·SQL 변경 계열은 사용하지 않는다. 모두 배열 인자로 호출한다.
$stopArgs = @('compose', '-p', $sourceProject, '-f', $composeFile, 'stop')
$upArgs   = @('compose', '-p', $targetProject, '-f', $composeFile, 'up', '-d', '--build')

if ($PSCmdlet.ShouldProcess("$sourceProject stop → $targetProject up -d --build", "주몽 로컬 환경 전환")) {
    try {
        Write-Info "대상이 아닌 프로젝트를 중지합니다: $sourceProject"
        & docker @stopArgs
        if ($LASTEXITCODE -ne 0) { throw "프로젝트 '$sourceProject' 중지에 실패했습니다(exit $LASTEXITCODE)." }

        Write-Info "대상 프로젝트를 기동합니다: $targetProject (up -d --build)"
        & docker @upArgs
        if ($LASTEXITCODE -ne 0) { throw "프로젝트 '$targetProject' 기동에 실패했습니다(exit $LASTEXITCODE)." }

        # 종료 코드 0은 Compose 기동 명령의 완료일 뿐, web/DB 정상 여부가 아니다. 호스트 주소는 하드코딩하지 않는다.
        Write-Info "Compose 기동 명령이 종료 코드 0으로 끝났습니다(대상: '$targetProject'). web/DB 상태는 아직 확인하지 않았습니다 — 접속 주소와 /health 확인 방법은 docs/ENVIRONMENT.md와 docs/LOCAL_DATA_ISOLATION.md를 참고해 직접 확인하세요."
    }
    catch {
        # 복구는 삭제 없이, 이 스크립트를 다시 실행하는 방식을 권장한다(-f 저장소 compose 경로·legacy 볼륨 확인 포함).
        # 기존 볼륨이 없을 수 있으므로 raw 'up'(빈 볼륨 생성 위험)은 안내하지 않는다.
        Write-Warning "전환 중 문제가 발생했습니다: $($_.Exception.Message)"
        Write-Warning "이 스크립트는 기존 DB·볼륨을 삭제·초기화하지 않았습니다."
        Write-Warning "복구: 저장소 루트에서 이 스크립트를 다시 실행하세요(볼륨 확인·-f 경로 포함): powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target $Target"
        Write-Warning "실행 중인 대상 컨테이너만 멈추려면(데이터 보존): docker compose -p $targetProject -f ""$composeFile"" stop"
        Write-Warning "기존(legacy)로 되돌리려면: powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target legacy  (기존 볼륨이 없으면 빈 DB를 만들지 않고 중단합니다)"
        throw
    }
}
