param([string]$base = "")
# Fast PowerShell background removal using LockBits
Add-Type -AssemblyName System.Drawing

if ($base -eq "") { $base = $args[0] }
Write-Host "Base path: $base"
$threshold = 55

function Remove-BgFast {
    param($inputPath, $outputPath)
    
    $bytes = [System.IO.File]::ReadAllBytes($inputPath)
    # Check if PNG with alpha already
    if ($bytes.Length -ge 8 -and $bytes[0] -eq 0x89 -and $bytes[1] -eq 0x50) {
        # Try to check pixel format
        try {
            $testBmp = New-Object System.Drawing.Bitmap($inputPath)
            if ($testBmp.PixelFormat -match "Argb|Alpha") {
                Write-Host "  Already PNG with alpha, copying as-is"
                Copy-Item $inputPath $outputPath -Force
                $testBmp.Dispose()
                return
            }
            $testBmp.Dispose()
        } catch {
            Write-Host "  PNG but cannot read format, processing"
        }
    }
    
    $bmp = New-Object System.Drawing.Bitmap($inputPath)
    $w = $bmp.Width
    $h = $bmp.Height
    Write-Host "  ${w}x${h}"
    
    # Lock bits for fast read
    $rect = New-Object System.Drawing.Rectangle(0, 0, $w, $h)
    $bmpData = $bmp.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::ReadOnly, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $ptr = $bmpData.Scan0
    $stride = $bmpData.Stride
    $pixelCount = $w * $h
    $rgbValues = New-Object byte[] ($pixelCount * 4)
    [System.Runtime.InteropServices.Marshal]::Copy($ptr, $rgbValues, 0, $pixelCount * 4)
    $bmp.UnlockBits($bmpData)
    $bmp.Dispose()
    
    # Sample background from corners
    $sampleSize = [Math]::Min(25, [Math]::Min([int]($w/4), [int]($h/4)))
    $rSum = $gSum = $bSum = $count = 0
    for ($y = 0; $y -lt $sampleSize; $y++) {
        for ($x = 0; $x -lt $sampleSize; $x++) {
            foreach ($cx in @($x, $w-1-$x)) {
                foreach ($cy in @($y, $h-1-$y)) {
                    $idx = ($cy * $w + $cx) * 4
                    $bSum += $rgbValues[$idx]
                    $gSum += $rgbValues[$idx+1]
                    $rSum += $rgbValues[$idx+2]
                    $count++
                }
            }
        }
    }
    $bgR = [int]($rSum / $count)
    $bgG = [int]($gSum / $count)
    $bgB = [int]($bSum / $count)
    Write-Host "  BG=($bgR,$bgG,$bgB), threshold=$threshold"
    
    # Create bg mask and flood fill from edges
    $isBg = New-Object 'bool[]' $pixelCount
    $threshSq = $threshold * $threshold * 3
    
    for ($i = 0; $i -lt $pixelCount; $i++) {
        $idx = $i * 4
        $dr = $rgbValues[$idx+2] - $bgR
        $dg = $rgbValues[$idx+1] - $bgG
        $db = $rgbValues[$idx] - $bgB
        $distSq = $dr*$dr + $dg*$dg + $db*$db
        if ($distSq -lt $threshSq) {
            $isBg[$i] = $true
        }
    }
    
    # Flood fill from edges (BFS)
    $connected = New-Object 'bool[]' $pixelCount
    $queue = New-Object System.Collections.Generic.List[int]
    $qHead = 0
    
    # Add edge pixels
    for ($x = 0; $x -lt $w; $x++) {
        if ($isBg[$x] -and -not $connected[$x]) {
            $connected[$x] = $true
            $queue.Add($x)
        }
        $bottomIdx = ($h-1)*$w + $x
        if ($isBg[$bottomIdx] -and -not $connected[$bottomIdx]) {
            $connected[$bottomIdx] = $true
            $queue.Add($bottomIdx)
        }
    }
    for ($y = 0; $y -lt $h; $y++) {
        $leftIdx = $y * $w
        if ($isBg[$leftIdx] -and -not $connected[$leftIdx]) {
            $connected[$leftIdx] = $true
            $queue.Add($leftIdx)
        }
        $rightIdx = $y * $w + $w - 1
        if ($isBg[$rightIdx] -and -not $connected[$rightIdx]) {
            $connected[$rightIdx] = $true
            $queue.Add($rightIdx)
        }
    }
    
    while ($qHead -lt $queue.Count) {
        $cur = $queue[$qHead++]
        $cy = [int]($cur / $w)
        $cx = $cur % $w
        # 4 neighbors
        if ($cy -gt 0) {
            $n = $cur - $w
            if ($isBg[$n] -and -not $connected[$n]) { $connected[$n] = $true; $queue.Add($n) }
        }
        if ($cy -lt $h-1) {
            $n = $cur + $w
            if ($isBg[$n] -and -not $connected[$n]) { $connected[$n] = $true; $queue.Add($n) }
        }
        if ($cx -gt 0) {
            $n = $cur - 1
            if ($isBg[$n] -and -not $connected[$n]) { $connected[$n] = $true; $queue.Add($n) }
        }
        if ($cx -lt $w-1) {
            $n = $cur + 1
            if ($isBg[$n] -and -not $connected[$n]) { $connected[$n] = $true; $queue.Add($n) }
        }
    }
    
    # Apply alpha: 0 for connected bg, 200 for edge, 255 for fg
    $removed = 0
    $edge = 0
    for ($i = 0; $i -lt $pixelCount; $i++) {
        if ($connected[$i]) {
            $rgbValues[$i*4+3] = 0
            $removed++
        } else {
            # Check if edge (adjacent to connected bg)
            $cy = [int]($i / $w)
            $cx = $i % $w
            $isEdge = $false
            if ($cy -gt 0 -and $connected[$i-$w]) { $isEdge = $true }
            elseif ($cy -lt $h-1 -and $connected[$i+$w]) { $isEdge = $true }
            elseif ($cx -gt 0 -and $connected[$i-1]) { $isEdge = $true }
            elseif ($cx -lt $w-1 -and $connected[$i+1]) { $isEdge = $true }
            
            if ($isEdge) {
                $rgbValues[$i*4+3] = 200
                $edge++
            } else {
                $rgbValues[$i*4+3] = 255
            }
        }
    }
    Write-Host "  Removed=$removed, edge=$edge"
    
    # Write output PNG
    $outBmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $outData = $outBmp.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::WriteOnly, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    [System.Runtime.InteropServices.Marshal]::Copy($rgbValues, 0, $outData.Scan0, $pixelCount * 4)
    $outBmp.UnlockBits($outData)
    $outBmp.Save($outputPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $outBmp.Dispose()
}

# Process all files
Get-ChildItem $base -Recurse -Filter "*.png" | Sort-Object FullName | ForEach-Object {
    Write-Host "Processing: $($_.Directory.Name)\$($_.Name)"
    try {
        Remove-BgFast $_.FullName $_.FullName
    } catch {
        Write-Host "  ERROR: $_"
    }
}
Write-Host "All done!"
