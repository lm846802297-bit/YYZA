# PowerShell script: Convert JPEG(misnamed .png) to transparent PNG
Add-Type -AssemblyName System.Drawing

$base = "C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"
$threshold = 60  # color distance threshold for background
$feather = 1

function Get-BgColor {
    param($bmp, $sampleSize = 30)
    $w = $bmp.Width
    $h = $bmp.Height
    $s = [Math]::Min($sampleSize, [Math]::Min($w/4, $h/4))
    $pixels = @()
    for ($y = 0; $y -lt $s; $y++) {
        for ($x = 0; $x -lt $s; $x++) {
            $pixels += $bmp.GetPixel($x, $y)
            $pixels += $bmp.GetPixel($w-1-$x, $y)
            $pixels += $bmp.GetPixel($x, $h-1-$y)
            $pixels += $bmp.GetPixel($w-1-$x, $h-1-$y)
        }
    }
    $r = ($pixels | ForEach-Object { $_.R } | Measure-Object -Average).Average
    $g = ($pixels | ForEach-Object { $_.G } | Measure-Object -Average).Average
    $b = ($pixels | ForEach-Object { $_.B } | Measure-Object -Average).Average
    return [System.Drawing.Color]::FromArgb([int]$r, [int]$g, [int]$b)
}

function Remove-Bg {
    param($inputPath, $outputPath)
    
    # Check if already PNG with transparency
    $bytes = [System.IO.File]::ReadAllBytes($inputPath)
    if ($bytes[0] -eq 0x89 -and $bytes[1] -eq 0x50) {
        # It's a PNG - check if it has alpha
        $bmp = New-Object System.Drawing.Bitmap($inputPath)
        if ($bmp.PixelFormat -match "Alpha|Argb") {
            Write-Host "  Already PNG with alpha, copying"
            $bmp.Save($outputPath, [System.Drawing.Imaging.ImageFormat]::Png)
            $bmp.Dispose()
            return
        }
        $bmp.Dispose()
    }
    
    $bmp = New-Object System.Drawing.Bitmap($inputPath)
    $w = $bmp.Width
    $h = $bmp.Height
    Write-Host "  Image: ${w}x${h}"
    
    $bgColor = Get-BgColor $bmp
    Write-Host "  BG color: R=$($bgColor.R) G=$($bgColor.G) B=$($bgColor.B)"
    
    # Create new bitmap with alpha
    $result = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    
    # First pass: mark background pixels
    $isBg = New-Object 'bool[,]' $h, $w
    $removed = 0
    
    for ($y = 0; $y -lt $h; $y++) {
        for ($x = 0; $x -lt $w; $x++) {
            $p = $bmp.GetPixel($x, $y)
            $dr = [Math]::Abs($p.R - $bgColor.R)
            $dg = [Math]::Abs($p.G - $bgColor.G)
            $db = [Math]::Abs($p.B - $bgColor.B)
            $dist = [Math]::Sqrt($dr*$dr + $dg*$dg + $db*$db)
            if ($dist -lt $threshold) {
                $isBg[$y, $x] = $true
                $removed++
            }
        }
    }
    
    # Flood fill from edges to only remove connected background
    $visited = New-Object 'bool[,]' $h, $w
    $queue = New-Object System.Collections.Queue
    for ($x = 0; $x -lt $w; $x++) {
        if ($isBg[0, $x] -and -not $visited[0, $x]) {
            $visited[0, $x] = $true
            $queue.Enqueue(@(0, $x))
        }
        if ($isBg[$h-1, $x] -and -not $visited[$h-1, $x]) {
            $visited[$h-1, $x] = $true
            $queue.Enqueue(@($h-1, $x))
        }
    }
    for ($y = 0; $y -lt $h; $y++) {
        if ($isBg[$y, 0] -and -not $visited[$y, 0]) {
            $visited[$y, 0] = $true
            $queue.Enqueue(@($y, 0))
        }
        if ($isBg[$y, $w-1] -and -not $visited[$y, $w-1]) {
            $visited[$y, $w-1] = $true
            $queue.Enqueue(@($y, $w-1))
        }
    }
    
    while ($queue.Count -gt 0) {
        $pos = $queue.Dequeue()
        $cy = $pos[0]
        $cx = $pos[1]
        foreach ($dy in @(-1, 0, 1)) {
            foreach ($dx in @(-1, 0, 1)) {
                if ($dy -eq 0 -and $dx -eq 0) { continue }
                if ($dy -ne 0 -and $dx -ne 0) { continue }  # 4-connectivity
                $ny = $cy + $dy
                $nx = $cx + $dx
                if ($ny -ge 0 -and $ny -lt $h -and $nx -ge 0 -and $nx -lt $w) {
                    if ($isBg[$ny, $nx] -and -not $visited[$ny, $nx]) {
                        $visited[$ny, $nx] = $true
                        $queue.Enqueue(@($ny, $nx))
                    }
                }
            }
        }
    }
    
    # Apply transparency
    $edgeCount = 0
    for ($y = 0; $y -lt $h; $y++) {
        for ($x = 0; $x -lt $w; $x++) {
            if ($visited[$y, $x]) {
                $result.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(0, 0, 0, 0))
            } else {
                $p = $bmp.GetPixel($x, $y)
                # Check if edge pixel (adjacent to background)
                $isEdge = $false
                if ($feather -gt 0) {
                    foreach ($dy in @(-1, 0, 1)) {
                        foreach ($dx in @(-1, 0, 1)) {
                            if ($dy -eq 0 -and $dx -eq 0) { continue }
                            $ny = $y + $dy
                            $nx = $x + $dx
                            if ($ny -ge 0 -and $ny -lt $h -and $nx -ge 0 -and $nx -lt $w) {
                                if ($visited[$ny, $nx]) {
                                    $isEdge = $true
                                    break
                                }
                            }
                        }
                        if ($isEdge) { break }
                    }
                }
                if ($isEdge) {
                    $result.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(200, $p.R, $p.G, $p.B))
                    $edgeCount++
                } else {
                    $result.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(255, $p.R, $p.G, $p.B))
                }
            }
        }
    }
    
    Write-Host "  Removed $removed bg pixels, $edgeCount edge pixels feathered"
    
    $result.Save($outputPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    $result.Dispose()
}

# Process all files
Get-ChildItem $base -Recurse -Filter "*.png" | ForEach-Object {
    Write-Host "Processing: $($_.Directory.Name)\$($_.Name)"
    try {
        Remove-Bg $_.FullName $_.FullName
    } catch {
        Write-Host "  ERROR: $_"
    }
}

Write-Host "Done!"
