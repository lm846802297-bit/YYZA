# -*- coding: utf-8 -*-
"""纯Python PNG去背脚本 - 不依赖numpy/PIL"""
import zlib
import struct
import os
import sys
from collections import deque

def read_png(path):
    """读取PNG，返回(width, height, color_type, pixels)其中pixels为bytes(RGBA)"""
    with open(path, 'rb') as f:
        data = f.read()
    
    # Parse IHDR
    pos = 8
    idat_data = b''
    w = h = bit_depth = color_type = 0
    while pos < len(data):
        if pos + 8 > len(data):
            break
        length = struct.unpack('>I', data[pos:pos+4])[0]
        chunk_type = data[pos+4:pos+8]
        chunk_data = data[pos+8:pos+8+length]
        if chunk_type == b'IHDR':
            w = struct.unpack('>I', chunk_data[0:4])[0]
            h = struct.unpack('>I', chunk_data[4:8])[0]
            bit_depth = chunk_data[8]
            color_type = chunk_data[9]
        elif chunk_type == b'IDAT':
            idat_data += chunk_data
        elif chunk_type == b'IEND':
            break
        pos += 12 + length
    
    raw = zlib.decompress(idat_data)
    
    # Determine bytes per pixel
    if color_type == 6:  # RGBA
        bpp = 4
    elif color_type == 2:  # RGB
        bpp = 3
    elif color_type == 4:  # LA
        bpp = 2
    elif color_type == 0:  # L
        bpp = 1
    else:
        raise ValueError(f"Unsupported color type: {color_type}")
    
    stride = w * bpp
    
    # Unfilter rows
    pixels = bytearray(h * stride)
    prev_row = bytearray(stride)
    
    raw_pos = 0
    for y in range(h):
        filter_type = raw[raw_pos]
        raw_pos += 1
        row = bytearray(raw[raw_pos:raw_pos+stride])
        raw_pos += stride
        
        if filter_type == 0:  # None
            pass
        elif filter_type == 1:  # Sub
            for x in range(bpp, stride):
                row[x] = (row[x] + row[x-bpp]) & 0xFF
        elif filter_type == 2:  # Up
            for x in range(stride):
                row[x] = (row[x] + prev_row[x]) & 0xFF
        elif filter_type == 3:  # Average
            for x in range(stride):
                left = row[x-bpp] if x >= bpp else 0
                up = prev_row[x]
                row[x] = (row[x] + (left + up) // 2) & 0xFF
        elif filter_type == 4:  # Paeth
            for x in range(stride):
                a = row[x-bpp] if x >= bpp else 0
                b = prev_row[x]
                c = prev_row[x-bpp] if x >= bpp else 0
                p = a + b - c
                pa = abs(p - a)
                pb = abs(p - b)
                pc = abs(p - c)
                if pa <= pb and pa <= pc:
                    pr = a
                elif pb <= pc:
                    pr = b
                else:
                    pr = c
                row[x] = (row[x] + pr) & 0xFF
        
        pixels[y*stride:(y+1)*stride] = row
        prev_row = row
    
    return w, h, color_type, bytes(pixels)


def write_png(path, w, h, pixels_rgba):
    """写入RGBA PNG"""
    def make_chunk(chunk_type, data):
        chunk = chunk_type + data
        crc = struct.pack('>I', zlib.crc32(chunk) & 0xFFFFFFFF)
        return struct.pack('>I', len(data)) + chunk + crc
    
    # PNG signature
    sig = b'\x89PNG\r\n\x1a\n'
    
    # IHDR: 8-bit, RGBA (color type 6)
    ihdr_data = struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)
    ihdr = make_chunk(b'IHDR', ihdr_data)
    
    # Apply filter (type 0 = none) to each row
    stride = w * 4
    raw_data = bytearray()
    for y in range(h):
        raw_data.append(0)  # filter type none
        raw_data.extend(pixels_rgba[y*stride:(y+1)*stride])
    
    compressed = zlib.compress(bytes(raw_data), 9)
    idat = make_chunk(b'IDAT', compressed)
    iend = make_chunk(b'IEND', b'')
    
    with open(path, 'wb') as f:
        f.write(sig + ihdr + idat + iend)


def remove_background(input_path, output_path, threshold=45, feather=2):
    """去除背景，返回处理状态"""
    w, h, color_type, pixels = read_png(input_path)
    
    # Convert to RGBA if needed
    if color_type == 6:
        bpp = 4
        rgba = bytearray(pixels)
    elif color_type == 2:
        bpp = 3
        rgba = bytearray(w * h * 4)
        for i in range(w * h):
            rgba[i*4] = pixels[i*3]
            rgba[i*4+1] = pixels[i*3+1]
            rgba[i*4+2] = pixels[i*3+2]
            rgba[i*4+3] = 255
    else:
        print(f"  SKIP: unsupported color type {color_type}")
        return False
    
    # Check if already has transparency (many alpha=0 pixels)
    alpha_zero = 0
    for i in range(w * h):
        if rgba[i*4+3] == 0:
            alpha_zero += 1
    if alpha_zero > (w * h) * 0.1:
        print(f"  Already transparent ({alpha_zero} alpha=0 pixels), skipping")
        # Still copy to output
        write_png(output_path, w, h, bytes(rgba))
        return True
    
    # Sample background color from corners
    corner_pixels = []
    sample_size = min(20, w//4, h//4)
    for cy in range(sample_size):
        for cx in range(sample_size):
            idx = (cy * w + cx) * 4
            corner_pixels.append((rgba[idx], rgba[idx+1], rgba[idx+2]))
            idx = (cy * w + (w-1-cx)) * 4
            corner_pixels.append((rgba[idx], rgba[idx+1], rgba[idx+2]))
            idx = ((h-1-cy) * w + cx) * 4
            corner_pixels.append((rgba[idx], rgba[idx+1], rgba[idx+2]))
            idx = ((h-1-cy) * w + (w-1-cx)) * 4
            corner_pixels.append((rgba[idx], rgba[idx+1], rgba[idx+2]))
    
    # Median background color
    corner_pixels.sort()
    mid = len(corner_pixels) // 2
    bg_r = corner_pixels[mid][0]
    bg_g = corner_pixels[mid][1]
    bg_b = corner_pixels[mid][2]
    print(f"  BG color: ({bg_r}, {bg_g}, {bg_b})")
    
    # Create mask: True = candidate background
    mask = bytearray(w * h)
    for i in range(w * h):
        r, g, b = rgba[i*4], rgba[i*4+1], rgba[i*4+2]
        dist = ((r-bg_r)**2 + (g-bg_g)**2 + (b-bg_b)**2) ** 0.5
        if dist < threshold:
            mask[i] = 1
    
    # Flood fill from edges
    bg_mask = bytearray(w * h)
    q = deque()
    for x in range(w):
        if mask[x] and not bg_mask[x]:
            bg_mask[x] = 1
            q.append((0, x))
        if mask[(h-1)*w+x] and not bg_mask[(h-1)*w+x]:
            bg_mask[(h-1)*w+x] = 1
            q.append((h-1, x))
    for y in range(h):
        if mask[y*w] and not bg_mask[y*w]:
            bg_mask[y*w] = 1
            q.append((y, 0))
        if mask[y*w+w-1] and not bg_mask[y*w+w-1]:
            bg_mask[y*w+w-1] = 1
            q.append((y, w-1))
    
    while q:
        y, x = q.popleft()
        for dy, dx in [(-1,0),(1,0),(0,-1),(0,1)]:
            ny, nx = y+dy, x+dx
            if 0 <= ny < h and 0 <= nx < w:
                ni = ny*w+nx
                if mask[ni] and not bg_mask[ni]:
                    bg_mask[ni] = 1
                    q.append((ny, nx))
    
    # Set alpha=0 for background
    removed = 0
    for i in range(w * h):
        if bg_mask[i]:
            rgba[i*4+3] = 0
            removed += 1
    
    print(f"  Removed {removed} background pixels")
    
    # Simple feather: for edge pixels (alpha=255 but adjacent to alpha=0), reduce alpha slightly
    if feather > 0:
        edge_alpha = bytearray(w * h)
        for y in range(h):
            for x in range(w):
                i = y*w+x
                if rgba[i*4+3] == 255:
                    for dy, dx in [(-1,0),(1,0),(0,-1),(0,1)]:
                        ny, nx = y+dy, x+dx
                        if 0 <= ny < h and 0 <= nx < w:
                            if rgba[(ny*w+nx)*4+3] == 0:
                                edge_alpha[i] = 1
                                break
        for i in range(w * h):
            if edge_alpha[i]:
                rgba[i*4+3] = 180  # semi-transparent edge
    
    write_png(output_path, w, h, bytes(rgba))
    return True


if __name__ == '__main__':
    base = r'C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分'
    for root, dirs, files in os.walk(base):
        for f in sorted(files):
            if f.endswith('.png'):
                path = os.path.join(root, f)
                rel = os.path.relpath(path, base)
                print(f"Processing: {rel}")
                try:
                    remove_background(path, path, threshold=50, feather=1)
                except Exception as e:
                    print(f"  ERROR: {e}")
    print("Done!")
