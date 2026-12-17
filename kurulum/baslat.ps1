#Requires -Version 5.1
<#
Türkçe Veri Asistanı başlatıcısı (Baslat.bat bunu çağırır). Windows PowerShell 5.1 ile çalışır.

Sıra: Python 3.14 (yoksa uv kurar) -> .venv ve gereksinimler -> model dosyaları (eksikse indirir, SHA256 ile doğrular)
-> model sunucusu (arka planda, /health beklenir) -> Streamlit -> tarayıcı. Pencere kapanınca ya da Ctrl+C'ye
basılınca iki süreç de kapanır (Windows iş nesnesi: başlatıcı ölünce çocuklar da ölür).

İndirme adresleri yalnız kurulum/kaynaklar.json'dadır. Dosya adları ve klasörler nlu/model_sunucu.py'den okunur
(python -m nlu.model_sunucu --argumanlar), böylece TVA_YEREL_MODELLER, TVA_LLAMA_DIZIN, TVA_MODEL_DIZIN,
TVA_ADAPTOR_DIZIN ve TVA_MODEL_SUNUCU burada da geçerlidir.

Günlükler: ~/.turkce_veri_asistani/gunluk/ (TVA_UYGULAMA_KLASORU ile değişir). Günlüklere tablo değeri yazılmaz:
başlatıcı yalnız kendi adımlarını, llama-server yükleme ve süre satırlarını, Streamlit başlangıç satırlarını yazar.

Deneme için anahtarlar ve ortam değişkenleri:
  -Denetle          hiçbir şey indirmez ve başlatmaz; eksikleri yazar (çıkış 0: tamam, 2: eksik var)
  TVA_VENV          sanal ortam klasörü (varsayılan: proje\.venv)
  TVA_KAYNAKLAR     kaynaklar.json yerine başka bir dosya
  TVA_PYTHON_YOK=1  bilgisayardaki Python'u görmezden gel (uv yolunu denemek için)
  TVA_STREAMLIT_PORT (varsayılan 8501), TVA_SUNUCU_BEKLEME (sn, varsayılan 600)
  TVA_LLAMA_TURU    cpu ya da cuda: llama.cpp indirilirken kart denetimi yerine bu kullanılır
#>
param([switch]$Denetle)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'

$KOK = Split-Path -Parent $PSScriptRoot
$UYG = if ($env:TVA_UYGULAMA_KLASORU) { $env:TVA_UYGULAMA_KLASORU } else { Join-Path $HOME '.turkce_veri_asistani' }
$GUNLUK = Join-Path $UYG 'gunluk'
$ARACLAR = Join-Path $UYG 'araclar'
$VENV = if ($env:TVA_VENV) { $env:TVA_VENV } else { Join-Path $KOK '.venv' }
$VPY = Join-Path $VENV 'Scripts\python.exe'
$KAYNAK_DOSYASI = if ($env:TVA_KAYNAKLAR) { $env:TVA_KAYNAKLAR } else { Join-Path $PSScriptRoot 'kaynaklar.json' }
$ST_PORT = if ($env:TVA_STREAMLIT_PORT) { [int]$env:TVA_STREAMLIT_PORT } else { 8501 }
$BEKLEME = if ($env:TVA_SUNUCU_BEKLEME) { [int]$env:TVA_SUNUCU_BEKLEME } else { 600 }
$ZAMAN = Get-Date -Format 'yyyyMMdd_HHmmss'

New-Item -ItemType Directory -Force -Path $GUNLUK, $ARACLAR | Out-Null
$BASLATICI_GUNLUGU = Join-Path $GUNLUK "baslatici_$ZAMAN.log"
# 30 günden eski günlükler silinir (yalnız bu klasördeki .log dosyaları)
Get-ChildItem $GUNLUK -Filter *.log -ErrorAction SilentlyContinue |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } | Remove-Item -Force -ErrorAction SilentlyContinue

$UTF8_BOMSUZ = New-Object Text.UTF8Encoding $false
# Add-Content PowerShell 5.1'de ara sıra "Akış okunabilir değildi" hatası veriyor; doğrudan .NET ile eklenir.
function Gunluge([string]$m) { [IO.File]::AppendAllText($BASLATICI_GUNLUGU, ("{0:HH:mm:ss} {1}`r`n" -f (Get-Date), $m), $UTF8_BOMSUZ) }
function Yaz([string]$m, [string]$renk = 'Gray') { Write-Host $m -ForegroundColor $renk; Gunluge $m }
function Adim([string]$m) { Yaz "`n== $m" 'Cyan' }

class Durdur : Exception { [int]$Kod; Durdur([string]$m, [int]$k) : base($m) { $this.Kod = $k } }
function Dur([string]$m, [int]$kod = 1) { throw [Durdur]::new($m, $kod) }

function Tirnak([string]$a) {
    if ($a -eq '') { return '""' }
    if ($a -notmatch '[\s"]') { return $a }
    return '"' + ($a -replace '(\\*)"', '$1$1\"' -replace '(\\+)$', '$1$1') + '"'
}

# Yerel bir programı çalıştırıp çıktısını yakalar (PowerShell 5.1'in stderr davranışına takılmadan).
function Calistir([string]$exe, [string[]]$argumanlar, [int]$zamanAsimiSn = 120) {
    $si = New-Object Diagnostics.ProcessStartInfo
    $si.FileName = $exe
    $si.Arguments = ($argumanlar | ForEach-Object { Tirnak $_ }) -join ' '
    $si.UseShellExecute = $false; $si.CreateNoWindow = $true
    $si.RedirectStandardOutput = $true; $si.RedirectStandardError = $true
    $si.StandardOutputEncoding = [Text.Encoding]::UTF8; $si.StandardErrorEncoding = [Text.Encoding]::UTF8
    $si.WorkingDirectory = $KOK
    try { $p = [Diagnostics.Process]::Start($si) } catch { return @{ Kod = -1; Cikti = ''; Hata = $_.Exception.Message } }
    $c = $p.StandardOutput.ReadToEndAsync(); $h = $p.StandardError.ReadToEndAsync()
    if (-not $p.WaitForExit($zamanAsimiSn * 1000)) { try { $p.Kill() } catch { }; return @{ Kod = -2; Cikti = ''; Hata = 'zaman aşımı' } }
    return @{ Kod = $p.ExitCode; Cikti = $c.Result; Hata = $h.Result }
}

function Boyut([double]$b) { if ($b -ge 1GB) { '{0:N1} GB' -f ($b / 1GB) } else { '{0:N0} MB' -f ($b / 1MB) } }

function Disk-Yeter([string]$klasor, [double]$gereken) {
    $kok = [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($klasor))
    $bos = (New-Object IO.DriveInfo $kok).AvailableFreeSpace
    if ($bos -lt $gereken) {
        Dur ("Diskte yer yok: {0} sürücüsünde {1} boş, en az {2} gerekiyor. Yer açıp Baslat.bat'i yeniden çalıştırın." -f $kok, (Boyut $bos), (Boyut $gereken))
    }
}

# Kaldığı yerden süren, ilerleme gösteren, SHA256 ile doğrulayan indirme. Hata olursa hedef dosya oluşmaz.
function Indir([string]$url, [string]$hedef, [double]$boyut, [string]$sha) {
    Add-Type -AssemblyName System.Net.Http
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $hedef) | Out-Null
    Disk-Yeter (Split-Path -Parent $hedef) ($boyut * 1.05)
    $parca = "$hedef.part"
    $bas = if (Test-Path $parca) { (Get-Item $parca).Length } else { 0 }
    if ($bas -gt $boyut) { Remove-Item $parca -Force; $bas = 0 }
    $ad = Split-Path -Leaf $hedef
    Yaz ("  İndiriliyor: {0} ({1}){2}" -f $ad, (Boyut $boyut), $(if ($bas) { ", kaldığı yerden: " + (Boyut $bas) } else { '' }))
    Gunluge "  adres: $url"
    if ($bas -lt $boyut) {
        $istemci = New-Object Net.Http.HttpClient
        $istemci.Timeout = [TimeSpan]::FromHours(6)
        $istek = New-Object Net.Http.HttpRequestMessage ([Net.Http.HttpMethod]::Get), $url
        if ($bas -gt 0) { $istek.Headers.Range = New-Object Net.Http.Headers.RangeHeaderValue $bas, $null }
        try { $yanit = $istemci.SendAsync($istek, [Net.Http.HttpCompletionOption]::ResponseHeadersRead).GetAwaiter().GetResult() }
        catch { Dur ("İndirilemedi: {0}`n  Adres: {1}`n  Neden: {2}`n  İnternet bağlantınızı denetleyin." -f $ad, $url, $_.Exception.GetBaseException().Message) }
        $kod = [int]$yanit.StatusCode
        if ($kod -eq 200 -and $bas -gt 0) { $bas = 0 }        # sunucu kaldığı yerden vermedi: baştan
        elseif ($kod -ne 200 -and $kod -ne 206) {
            Dur ("İndirilemedi: {0} (HTTP {1}).`n  Adres: {2}" -f $ad, $kod, $url) 3
        }
        $kaynak = $yanit.Content.ReadAsStreamAsync().GetAwaiter().GetResult()
        $mod = if ($bas -gt 0) { [IO.FileMode]::Append } else { [IO.FileMode]::Create }
        $yaz = New-Object IO.FileStream $parca, $mod, ([IO.FileAccess]::Write)
        $tampon = New-Object byte[] (1MB)
        $sayac = [Diagnostics.Stopwatch]::StartNew(); $son = -1; $alinan = $bas; $basAlinan = $bas
        try {
            while (($n = $kaynak.Read($tampon, 0, $tampon.Length)) -gt 0) {
                $yaz.Write($tampon, 0, $n); $alinan += $n
                if ($sayac.Elapsed.TotalSeconds -ge $son + 1) {
                    $son = [math]::Floor($sayac.Elapsed.TotalSeconds)
                    $hiz = ($alinan - $basAlinan) / [math]::Max($sayac.Elapsed.TotalSeconds, 0.1)
                    $kalan = if ($hiz -gt 0) { [TimeSpan]::FromSeconds(($boyut - $alinan) / $hiz).ToString('hh\:mm\:ss') } else { '?' }
                    Write-Host -NoNewline ("`r  %{0,5:N1}  {1} / {2}  {3}/sn  kalan {4}   " -f (100 * $alinan / $boyut), (Boyut $alinan), (Boyut $boyut), (Boyut $hiz), $kalan)
                }
            }
        } finally { $yaz.Dispose(); $kaynak.Dispose(); $istemci.Dispose() }
        Write-Host ''
    }
    $uzunluk = (Get-Item $parca).Length
    if ($uzunluk -ne $boyut) { Dur ("İndirme yarım kaldı: {0} ({1} / {2} bayt). Baslat.bat'i yeniden çalıştırın; kaldığı yerden sürer." -f $ad, $uzunluk, $boyut) }
    Yaz "  SHA256 denetleniyor..."
    $gercek = (Get-FileHash $parca -Algorithm SHA256).Hash.ToLower()
    if ($gercek -ne $sha.ToLower()) {
        Remove-Item $parca -Force
        Dur ("İndirilen dosya bozuk ya da farklı: {0}`n  Beklenen SHA256: {1}`n  Gelen SHA256:    {2}`n  Dosya silindi; Baslat.bat'i yeniden çalıştırın." -f $ad, $sha, $gercek)
    }
    Move-Item -Force $parca $hedef
    Yaz "  Tamam: $ad (SHA256 doğru)" 'Green'
}

# Daha önce doğrulanmış dosyalar (yol, boyut, değişme zamanı) yeniden özetlenmez: 5 GB her açılışta özetlenmesin.
$DOGRULANAN_DOSYASI = Join-Path $UYG 'dogrulanan_dosyalar.json'
function Dogrulanmis-Mi([string]$yol, [string]$sha) {
    $f = Get-Item $yol
    $anahtar = "{0}|{1}|{2}" -f $f.FullName, $f.Length, $f.LastWriteTimeUtc.Ticks
    $kayit = @{}
    if (Test-Path $DOGRULANAN_DOSYASI) {
        try { (Get-Content $DOGRULANAN_DOSYASI -Raw -Encoding UTF8 | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $kayit[$_.Name] = $_.Value } } catch { }
    }
    if ($kayit[$anahtar] -eq $sha) { return $true }
    Yaz ("  SHA256 denetleniyor: {0} ({1}; bir kez yapılır)" -f $f.Name, (Boyut $f.Length))
    $gercek = (Get-FileHash $yol -Algorithm SHA256).Hash.ToLower()
    if ($gercek -ne $sha.ToLower()) { return $false }
    $kayit[$anahtar] = $sha
    $kayit | ConvertTo-Json | Set-Content $DOGRULANAN_DOSYASI -Encoding UTF8
    return $true
}

# Başlatılan süreçler bu iş nesnesine girer: başlatıcı hangi yolla kapanırsa kapansın (pencere kapatma dahil)
# Windows iş nesnesindeki süreçleri de öldürür (JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE).
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class TvaIsNesnesi {
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr CreateJobObject(IntPtr a, string ad);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool SetInformationJobObject(IntPtr is_, int sinif, IntPtr bilgi, uint uzunluk);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool AssignProcessToJobObject(IntPtr is_, IntPtr surec);
    [StructLayout(LayoutKind.Sequential)] struct Temel { public long a; public long b; public uint LimitFlags; public UIntPtr c; public UIntPtr d; public uint e; public UIntPtr f; public uint g; public uint h; }
    [StructLayout(LayoutKind.Sequential)] struct GirdiCikti { public ulong a, b, c, d, e, f; }
    [StructLayout(LayoutKind.Sequential)] struct Genis { public Temel T; public GirdiCikti G; public UIntPtr p1, p2, p3, p4; }
    static IntPtr is_ = IntPtr.Zero;
    public static void Kur() {
        is_ = CreateJobObject(IntPtr.Zero, null);
        if (is_ == IntPtr.Zero) throw new Exception("CreateJobObject " + Marshal.GetLastWin32Error());
        Genis g = new Genis(); g.T.LimitFlags = 0x2000;
        int n = Marshal.SizeOf(typeof(Genis)); IntPtr p = Marshal.AllocHGlobal(n);
        try { Marshal.StructureToPtr(g, p, false); if (!SetInformationJobObject(is_, 9, p, (uint)n)) throw new Exception("SetInformationJobObject " + Marshal.GetLastWin32Error()); }
        finally { Marshal.FreeHGlobal(p); }
    }
    public static void Ekle(IntPtr surec) { if (!AssignProcessToJobObject(is_, surec)) throw new Exception("AssignProcessToJobObject " + Marshal.GetLastWin32Error()); }
}
'@

function Port-Sahibi([int]$port) {
    $b = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $b) { return $null }
    $s = Get-Process -Id $b.OwningProcess -ErrorAction SilentlyContinue
    return ("{0} (PID {1})" -f $(if ($s) { $s.ProcessName } else { '?' }), $b.OwningProcess)
}

function Son-Satirlar([string]$yol, [int]$n = 15) {
    if (Test-Path $yol) { Get-Content $yol -Tail $n -Encoding UTF8 | ForEach-Object { "    $_" } }
}

$surecler = @()
$cikisKodu = 0
try {
    Yaz ("Türkçe Veri Asistanı başlatılıyor ({0})" -f (Get-Date -Format 'dd.MM.yyyy HH:mm')) 'White'
    Yaz "Günlük: $BASLATICI_GUNLUGU"
    if (-not (Test-Path $KAYNAK_DOSYASI)) { Dur "Yapılandırma dosyası yok: $KAYNAK_DOSYASI" }
    $K = Get-Content $KAYNAK_DOSYASI -Raw -Encoding UTF8 | ConvertFrom-Json

    # --- OneDrive ----------------------------------------------------------------------------------------------
    $od = @($env:OneDrive, $env:OneDriveConsumer, $env:OneDriveCommercial) | Where-Object { $_ } | Select-Object -Unique
    foreach ($o in $od) {
        if ($KOK.StartsWith($o, [StringComparison]::OrdinalIgnoreCase)) {
            Yaz "`nUYARI: Proje OneDrive klasöründe: $KOK" 'Yellow'
            Yaz ("  OneDrive .venv klasörünü (yüz binlerce küçük dosya) eşitlemeye çalışır: yavaşlık, çakışma ve bozulma" +
                 "`n  olabilir. En sağlamı projeyi OneDrive dışına taşımak (ör. C:\Projeler\TurkceVeriAsistani)." +
                 "`n  Taşıyamıyorsanız TVA_VENV ortam değişkeniyle sanal ortamı OneDrive dışına koyun" +
                 "`n  (ör. setx TVA_VENV `"$HOME\.turkce_veri_asistani\venv`"). Model dosyaları zaten OneDrive dışında:" +
                 "`n  $HOME\yerel_modeller (TVA_YEREL_MODELLER).") 'Yellow'
            if ($VENV.StartsWith($o, [StringComparison]::OrdinalIgnoreCase)) { Yaz "  Şu anki sanal ortam da OneDrive içinde: $VENV" 'Yellow' }
            break
        }
    }

    # --- Python ------------------------------------------------------------------------------------------------
    Adim "Python $($K.python.surum)"
    $istenen = [string]$K.python.surum
    if (-not (Test-Path $VPY)) {
        $temelPython = $null
        if ($env:TVA_PYTHON_YOK -ne '1') {
            $adaylar = @()
            if (Get-Command py -ErrorAction SilentlyContinue) { $adaylar += , @('py', "-$istenen") }
            if (Get-Command python -ErrorAction SilentlyContinue) { $adaylar += , @('python') }
            foreach ($a in $adaylar) {
                $r = Calistir $a[0] (@($a | Select-Object -Skip 1) + @('-c', 'import sys;print("%d.%d"%sys.version_info[:2]);print(sys.executable)')) 30
                $satir = ($r.Cikti -split "`r?`n") | Where-Object { $_ }
                if ($r.Kod -eq 0 -and $satir.Count -ge 2 -and $satir[0] -eq $istenen) { $temelPython = $satir[1]; break }
                if ($r.Kod -eq 0 -and $satir.Count -ge 1) { Yaz "  Bulunan Python $($satir[0]) ($($a -join ' ')): uygun değil, $istenen gerekiyor." }
            }
        }
        if ($Denetle) {
            Yaz ("  Sanal ortam yok: {0}. {1}" -f $VENV, $(if ($temelPython) { "Python $istenen bulundu: $temelPython" } else { "Python $istenen yok; uv ile kurulacak." })) 'Yellow'
            $cikisKodu = 2
        } elseif ($temelPython) {
            Yaz "  Python $istenen bulundu: $temelPython"
            Yaz "  Sanal ortam oluşturuluyor: $VENV"
            $r = Calistir $temelPython @('-m', 'venv', $VENV) 600
            if ($r.Kod -ne 0) { Dur ("Sanal ortam oluşturulamadı ({0}):`n{1}" -f $VENV, $r.Hata) }
        } else {
            # uv: Python'u kullanıcının klasörüne kendisi kurar (yönetici izni gerekmez); sürümü sabit, SHA256 doğrulanır.
            Yaz "  Bu bilgisayarda Python $istenen bulunamadı; uv ile kurulacak (yönetici izni gerekmez)." 'Yellow'
            $mimari = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'arm64' } else { 'x64' }
            $uvBilgi = $K.uv.dosyalar.$mimari
            $uvKlasor = Join-Path $ARACLAR "uv-$($K.uv.surum)"
            $uv = Join-Path $uvKlasor 'uv.exe'
            if (-not (Test-Path $uv)) {
                $zip = Join-Path $ARACLAR "uv-$($K.uv.surum)-$mimari.zip"
                Indir $uvBilgi.url $zip $uvBilgi.boyut $uvBilgi.sha256
                Expand-Archive -Force $zip $uvKlasor
                Remove-Item $zip -Force
            }
            Yaz "  Python $istenen kuruluyor (uv)..."
            & $uv python install $istenen
            if ($LASTEXITCODE -ne 0) { Dur "uv Python $istenen kuramadı (çıkış $LASTEXITCODE). İnternet bağlantısını denetleyin." }
            Yaz "  Sanal ortam oluşturuluyor: $VENV"
            & $uv venv --seed --python $istenen $VENV
            if ($LASTEXITCODE -ne 0) { Dur "uv sanal ortamı oluşturamadı (çıkış $LASTEXITCODE)." }
        }
    }
    if (Test-Path $VPY) {
        $r = Calistir $VPY @('-c', 'import sys;print("%d.%d"%sys.version_info[:2])') 30
        $surum = $r.Cikti.Trim()
        if ($r.Kod -ne 0) { Dur "Sanal ortamdaki Python çalışmıyor: $VPY`n  Klasörü silip ($VENV) Baslat.bat'i yeniden çalıştırın." }
        if ($surum -ne $istenen) { Dur "Sanal ortam Python $surum ile kurulmuş, $istenen gerekiyor: $VENV`n  Klasörü silip Baslat.bat'i yeniden çalıştırın." }
        Yaz "  Sanal ortam: $VENV (Python $surum)"

        # --- gereksinimler: requirements.txt değişmediyse yeniden kurulmaz ------------------------------------
        $gereksinim = Join-Path $KOK 'requirements.txt'
        $ozet = (Get-FileHash $gereksinim -Algorithm SHA256).Hash
        $damga = Join-Path $VENV 'tva_gereksinimler.sha256'
        $eski = if (Test-Path $damga) { (Get-Content $damga -Raw).Trim() } else { '' }
        if ($eski -ne $ozet) {
            if ($Denetle) { Yaz "  Gereksinimler kurulacak (requirements.txt değişti ya da ilk kurulum)." 'Yellow'; $cikisKodu = 2 }
            else {
                Adim "Gereksinimler kuruluyor (ilk kurulumda birkaç dakika sürebilir)"
                $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
                $pipGunlugu = Join-Path $GUNLUK "pip_$ZAMAN.log"      # Tee-Object 5.1'de UTF-16 yazar; satır satır UTF-8
                & $VPY -m pip install --disable-pip-version-check -r $gereksinim 2>&1 |
                    ForEach-Object { $s = "$_"; Write-Host $s; [IO.File]::AppendAllText($pipGunlugu, $s + "`r`n", $UTF8_BOMSUZ) }
                $pipKod = $LASTEXITCODE; $ErrorActionPreference = $eap
                if ($pipKod -ne 0) { Dur "Gereksinimler kurulamadı (pip çıkış $pipKod). Ayrıntı: $(Join-Path $GUNLUK "pip_$ZAMAN.log")" }
                Set-Content $damga $ozet -Encoding ASCII
            }
        } else { Yaz "  Gereksinimler güncel (requirements.txt değişmemiş)." }
    }
    if (-not (Test-Path $VPY)) { Dur "Sanal ortam hazır değil; model dosyaları denetlenemedi." 2 }

    # --- model dosyaları ---------------------------------------------------------------------------------------
    Adim "Model dosyaları"
    $r = Calistir $VPY @('-m', 'nlu.model_sunucu', '--argumanlar') 60
    if ($r.Kod -ne 0) { Dur "Model sunucusu komutu okunamadı:`n$($r.Hata)" }
    $arg = @(($r.Cikti -split "`r?`n") | Where-Object { $_ -ne '' })
    $llamaExe = $arg[0]
    $modelYolu = $arg[[array]::IndexOf($arg, '-m') + 1]
    $loralar = @(for ($i = 0; $i -lt $arg.Count; $i++) { if ($arg[$i] -eq '--lora') { $arg[$i + 1] } })
    $sunucuHost = $arg[[array]::IndexOf($arg, '--host') + 1]
    $sunucuPort = [int]$arg[[array]::IndexOf($arg, '--port') + 1]
    $eksik = @()

    # llama.cpp
    if (Test-Path $llamaExe) { Yaz "  llama.cpp: $llamaExe" }
    else {
        $cuda = $false
        $smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
        if ($env:TVA_LLAMA_TURU) { $cuda = $env:TVA_LLAMA_TURU -eq 'cuda'; $smi = $null; Yaz "  TVA_LLAMA_TURU=$($env:TVA_LLAMA_TURU): $(if ($cuda) { 'CUDA' } else { 'CPU' }) derlemesi" }
        elseif ($smi) {
            $r = Calistir $smi.Source @('--query-gpu=name,driver_version', '--format=csv,noheader') 30
            if ($r.Kod -eq 0 -and $r.Cikti.Trim()) {
                $parca = $r.Cikti.Trim().Split("`n")[0].Split(',')
                $surucu = [double]($parca[1].Trim().Split('.')[0])
                if ($surucu -ge 551) { $cuda = $true; Yaz "  NVIDIA kartı: $($parca[0].Trim()) (sürücü $($parca[1].Trim())): CUDA derlemesi" }
                else { Yaz "  NVIDIA kartı var ama sürücü eski ($($parca[1].Trim()); CUDA 12.4 için en az 551): CPU derlemesi" 'Yellow' }
            }
        }
        if (-not $cuda -and -not $smi -and -not $env:TVA_LLAMA_TURU) { Yaz "  NVIDIA kartı bulunamadı: CPU derlemesi (komutlar daha yavaş cevaplanır)" 'Yellow' }
        $zipler = if ($cuda) { $K.llama_cpp.cuda } else { $K.llama_cpp.cpu }
        if ($Denetle) {
            $eksik += "llama.cpp $($K.llama_cpp.surum) ($(if ($cuda) { 'CUDA' } else { 'CPU' })): $llamaExe (indirilebilir)"
        } else {
            $klasor = Split-Path -Parent $llamaExe
            Disk-Yeter $klasor (($zipler | Measure-Object boyut -Sum).Sum * 3)
            foreach ($z in $zipler) {
                $zip = Join-Path $ARACLAR (Split-Path -Leaf $z.url)
                if (-not (Test-Path $zip)) { Indir $z.url $zip $z.boyut $z.sha256 }
                Yaz "  Açılıyor: $(Split-Path -Leaf $zip) -> $klasor"
                Expand-Archive -Force $zip $klasor
                Remove-Item $zip -Force
            }
            if (-not (Test-Path $llamaExe)) { Dur "llama.cpp açıldı ama $llamaExe bulunamadı." }
        }
    }

    # temel model
    $tm = $K.temel_model
    if ((Split-Path -Leaf $modelYolu) -ne $tm.dosya) { Dur "kaynaklar.json temel model adı ($($tm.dosya)) nlu/model_sunucu.py ile ($(Split-Path -Leaf $modelYolu)) uyuşmuyor." }
    if (Test-Path $modelYolu) {
        if (-not $Denetle -and -not (Dogrulanmis-Mi $modelYolu $tm.sha256)) { Dur "Temel model dosyası beklenen dosya değil (SHA256 tutmuyor): $modelYolu`n  Dosyayı silip Baslat.bat'i yeniden çalıştırın; doğrusu indirilir." }
        Yaz "  Temel model: $modelYolu"
    } elseif ($Denetle) { $eksik += "Temel model: $modelYolu (indirilebilir, $(Boyut $tm.boyut))" }
    else {
        Yaz "  Temel model yok; Hugging Face'ten indirilecek ($(Boyut $tm.boyut); bağlantıya göre 5-60 dakika)."
        Indir $tm.url $modelYolu $tm.boyut $tm.sha256
    }

    # LoRA adaptörleri
    foreach ($yol in $loralar) {
        $ad = Split-Path -Leaf $yol
        $a = $K.adaptorler | Where-Object { $_.dosya -eq $ad } | Select-Object -First 1
        if (-not $a) { Dur "kaynaklar.json'da $ad adaptörü yok (nlu/model_sunucu.py bunu bekliyor)." }
        if (Test-Path $yol) {
            if (-not $Denetle -and -not (Dogrulanmis-Mi $yol $a.sha256)) { Dur "Adaptör dosyası beklenen dosya değil (SHA256 tutmuyor): $yol`n  Dosyayı silip Baslat.bat'i yeniden çalıştırın; doğrusu indirilir (beklenen SHA256: $($a.sha256))." }
            Yaz "  Adaptör $($a.ad): $yol"
            continue
        }
        if ($Denetle) { $eksik += "Adaptör $($a.ad): $yol (adres: $($a.url))"; continue }
        try { Indir $a.url $yol $a.boyut $a.sha256 }
        catch [Durdur] {
            Dur ("Adaptör dosyası eksik ve indirilemedi: {0} ({1})`n  {2}`n  Dosyayı elle şu klasöre koyun: {3}`n  Beklenen SHA256: {4}" -f $ad, $a.ad, $_.Exception.Message, (Split-Path -Parent $yol), $a.sha256)
        }
    }

    if ($Denetle) {
        if ($eksik.Count) { Yaz "`nEksik dosyalar:" 'Yellow'; $eksik | ForEach-Object { Yaz "  - $_" 'Yellow' }; $cikisKodu = 2 }
        else { Yaz "`nModel dosyaları tamam." 'Green' }
        Yaz ("Denetim bitti (çıkış {0}); hiçbir şey indirilmedi ya da başlatılmadı." -f $cikisKodu)
    } else {

    # --- portlar -----------------------------------------------------------------------------------------------
    foreach ($p in @(@($sunucuPort, 'model sunucusu', 'TVA_MODEL_SUNUCU'), @($ST_PORT, 'uygulama', 'TVA_STREAMLIT_PORT'))) {
        if ($sahip = Port-Sahibi $p[0]) {
            Dur ("{0} portu ({1}) dolu: {2} kullanıyor.`n  Uygulama zaten açık olabilir (tarayıcıda http://localhost:{3} deneyin) ya da başka bir program bu portu tutuyor.`n  O programı kapatın ya da {4} ile başka port seçin." -f $p[1], $p[0], $sahip, $ST_PORT, $p[2])
        }
    }

    [TvaIsNesnesi]::Kur()

    # --- model sunucusu ----------------------------------------------------------------------------------------
    Adim "Model sunucusu başlatılıyor"
    $sunucuCikti = Join-Path $GUNLUK "model_sunucu_$ZAMAN.log"
    $sunucuHata = Join-Path $GUNLUK "model_sunucu_$ZAMAN.err.log"
    $sunucu = Start-Process -FilePath $llamaExe -ArgumentList (($arg | Select-Object -Skip 1 | ForEach-Object { Tirnak $_ }) -join ' ') `
        -WorkingDirectory (Split-Path -Parent $llamaExe) -RedirectStandardOutput $sunucuCikti -RedirectStandardError $sunucuHata `
        -NoNewWindow -PassThru
    [TvaIsNesnesi]::Ekle($sunucu.Handle); $surecler += $sunucu
    Yaz "  PID $($sunucu.Id); günlük: $sunucuHata"
    $saat = [Diagnostics.Stopwatch]::StartNew(); $hazir = $false
    while ($saat.Elapsed.TotalSeconds -lt $BEKLEME) {
        if ($sunucu.HasExited) {
            Yaz "  Model sunucusu kapandı (çıkış $($sunucu.ExitCode)). Günlüğün sonu:" 'Red'
            Son-Satirlar $sunucuHata | ForEach-Object { Yaz $_ 'Red' }
            Dur "Model sunucusu açılamadı. Günlük: $sunucuHata"
        }
        try {
            $y = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 -Uri "http://${sunucuHost}:$sunucuPort/health"
            if ($y.StatusCode -eq 200) { $hazir = $true; break }
        } catch { }
        Write-Host -NoNewline ("`r  Model yükleniyor... {0:N0} sn   " -f $saat.Elapsed.TotalSeconds)
        Start-Sleep -Milliseconds 1000
    }
    Write-Host ''
    if (-not $hazir) { Dur "Model sunucusu $BEKLEME sn içinde hazır olmadı. Günlük: $sunucuHata (TVA_SUNUCU_BEKLEME ile süre uzatılabilir)" }
    Yaz ("  Model sunucusu hazır ({0:N0} sn): http://{1}:{2}" -f $saat.Elapsed.TotalSeconds, $sunucuHost, $sunucuPort) 'Green'

    # --- Streamlit ---------------------------------------------------------------------------------------------
    Adim "Uygulama başlatılıyor"
    $stCikti = Join-Path $GUNLUK "streamlit_$ZAMAN.log"
    $stHata = Join-Path $GUNLUK "streamlit_$ZAMAN.err.log"
    # Yalnız bu bilgisayardan erişilir (127.0.0.1): ağdaki başka bilgisayarlar açamaz, Streamlit dış IP'yi sormaz.
    $stArg = @('-m', 'streamlit', 'run', (Join-Path $KOK 'app\streamlit_app.py'), '--server.headless', 'true',
               '--server.address', '127.0.0.1', '--server.port', "$ST_PORT", '--browser.gatherUsageStats', 'false')
    $st = Start-Process -FilePath $VPY -ArgumentList (($stArg | ForEach-Object { Tirnak $_ }) -join ' ') -WorkingDirectory $KOK `
        -RedirectStandardOutput $stCikti -RedirectStandardError $stHata -NoNewWindow -PassThru
    [TvaIsNesnesi]::Ekle($st.Handle); $surecler += $st
    $saat.Restart(); $hazir = $false
    while ($saat.Elapsed.TotalSeconds -lt 120) {
        if ($st.HasExited) { Son-Satirlar $stHata | ForEach-Object { Yaz $_ 'Red' }; Dur "Uygulama açılamadı. Günlük: $stHata" }
        try { if ((Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 -Uri "http://127.0.0.1:$ST_PORT/_stcore/health").StatusCode -eq 200) { $hazir = $true; break } } catch { }
        Start-Sleep -Milliseconds 500
    }
    if (-not $hazir) { Dur "Uygulama 120 sn içinde açılmadı. Günlük: $stHata" }
    $adres = "http://localhost:$ST_PORT"
    Yaz "`nUygulama açık: $adres" 'Green'
    Yaz "Kapatmak için bu pencereyi kapatın ya da Ctrl+C'ye basın; model sunucusu da kapanır." 'White'
    Start-Process $adres

    while (-not $sunucu.HasExited -and -not $st.HasExited) { Start-Sleep -Milliseconds 500 }
    if ($sunucu.HasExited) { Yaz "Model sunucusu beklenmedik biçimde kapandı (çıkış $($sunucu.ExitCode)). Günlük: $sunucuHata" 'Red'; $cikisKodu = 1 }
    if ($st.HasExited) { Yaz "Uygulama kapandı (çıkış $($st.ExitCode)). Günlük: $stHata" 'Red'; $cikisKodu = 1 }
    }
}
catch [Durdur] {
    Yaz "`nDURDU: $($_.Exception.Message)" 'Red'
    Yaz "Günlük: $BASLATICI_GUNLUGU" 'Red'
    $cikisKodu = $_.Exception.Kod
}
catch {
    Yaz "`nBeklenmeyen hata: $($_.Exception.Message)" 'Red'
    Gunluge ($_ | Out-String)
    Yaz "Günlük: $BASLATICI_GUNLUGU" 'Red'
    $cikisKodu = 1
}
finally {
    foreach ($s in $surecler) {
        if (-not $s.HasExited) {
            Gunluge "kapatılıyor: PID $($s.Id)"
            & taskkill.exe /PID $s.Id /T /F 2>&1 | Out-Null
        }
    }
    if ($surecler.Count) { Yaz "Model sunucusu ve uygulama kapatıldı." }
}
exit $cikisKodu
