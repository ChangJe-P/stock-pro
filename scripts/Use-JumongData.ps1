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
        throw "기존 'stock-pro'의 postgres-data 볼륨을 레이블로 찾을 수 없습니다. 빈 기존 DB를 자동 생성하지 않고 중단합니다. 기존 환경을 한 번도 실행하지 않았다면 먼저 'docker compose -p stock-pro up -d --build'로 생성하세요. 이 스크립트는 기존 DB를 변경하지 않았습니다."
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

        Write-Info "전환 완료: 현재 활성 프로젝트는 '$targetProject' 입니다. http://localhost:<FRONTEND_PORT>/health 로 확인하세요."
    }
    catch {
        Write-Warning "전환 중 문제가 발생했습니다: $($_.Exception.Message)"
        Write-Warning "이 스크립트는 기존 DB·볼륨을 삭제·초기화하지 않았습니다."
        Write-Warning "수동 복구(대상 재시도): docker compose -p $sourceProject stop  그리고  docker compose -p $targetProject up -d --build"
        Write-Warning "기존(legacy) 환경으로 되돌리기: docker compose -p $StudyProject stop  그리고  docker compose -p $LegacyProject up -d --build"
        throw
    }
}
