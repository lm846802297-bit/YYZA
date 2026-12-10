using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Collections.Generic;

public class BgRemover {
    public static void Process(string inputPath, string outputPath, int threshold) {
        byte[] bytes = File.ReadAllBytes(inputPath);
        // Check if already PNG with alpha
        if (bytes.Length >= 8 && bytes[0] == 0x89 && bytes[1] == 0x50) {
            try {
                using (MemoryStream ms = new MemoryStream(bytes))
                using (Bitmap test = new Bitmap(ms)) {
                    if ((test.PixelFormat & PixelFormat.Alpha) != 0 || test.PixelFormat == PixelFormat.Format32bppArgb) {
                        Console.WriteLine("  Already PNG with alpha, keeping");
                        return;
                    }
                }
            } catch {}
        }

        using (MemoryStream inMs = new MemoryStream(bytes))
        using (Bitmap bmp = new Bitmap(inMs)) {
            int w = bmp.Width;
            int h = bmp.Height;
            Console.WriteLine("  " + w + "x" + h);

            Rectangle rect = new Rectangle(0, 0, w, h);
            BitmapData data = bmp.LockBits(rect, ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
            int stride = data.Stride;
            int pixelCount = w * h;
            byte[] px = new byte[pixelCount * 4];
            System.Runtime.InteropServices.Marshal.Copy(data.Scan0, px, 0, pixelCount * 4);
            bmp.UnlockBits(data);

            // Sample background from corners
            int sampleSize = Math.Min(25, Math.Min(w / 4, h / 4));
            long rSum = 0, gSum = 0, bSum = 0, cnt = 0;
            for (int y = 0; y < sampleSize; y++) {
                for (int x = 0; x < sampleSize; x++) {
                    int[] xs = { x, w - 1 - x };
                    int[] ys = { y, h - 1 - y };
                    foreach (int cx in xs) {
                        foreach (int cy in ys) {
                            int idx = (cy * w + cx) * 4;
                            bSum += px[idx];
                            gSum += px[idx + 1];
                            rSum += px[idx + 2];
                            cnt++;
                        }
                    }
                }
            }
            byte bgR = (byte)(rSum / cnt);
            byte bgG = (byte)(gSum / cnt);
            byte bgB = (byte)(bSum / cnt);
            Console.WriteLine("  BG=(" + bgR + "," + bgG + "," + bgB + ") th=" + threshold);

            int threshSq = threshold * threshold * 3;
            bool[] isBg = new bool[pixelCount];
            for (int i = 0; i < pixelCount; i++) {
                int idx = i * 4;
                int dr = px[idx + 2] - bgR;
                int dg = px[idx + 1] - bgG;
                int db = px[idx] - bgB;
                if (dr * dr + dg * dg + db * db < threshSq) {
                    isBg[i] = true;
                }
            }

            // Flood fill from edges
            bool[] connected = new bool[pixelCount];
            Queue<int> q = new Queue<int>();
            for (int x = 0; x < w; x++) {
                if (isBg[x] && !connected[x]) { connected[x] = true; q.Enqueue(x); }
                int bi = (h - 1) * w + x;
                if (isBg[bi] && !connected[bi]) { connected[bi] = true; q.Enqueue(bi); }
            }
            for (int y = 0; y < h; y++) {
                int li = y * w;
                if (isBg[li] && !connected[li]) { connected[li] = true; q.Enqueue(li); }
                int ri = y * w + w - 1;
                if (isBg[ri] && !connected[ri]) { connected[ri] = true; q.Enqueue(ri); }
            }

            while (q.Count > 0) {
                int cur = q.Dequeue();
                int cy = cur / w;
                int cx = cur % w;
                if (cy > 0) { int n = cur - w; if (isBg[n] && !connected[n]) { connected[n] = true; q.Enqueue(n); } }
                if (cy < h - 1) { int n = cur + w; if (isBg[n] && !connected[n]) { connected[n] = true; q.Enqueue(n); } }
                if (cx > 0) { int n = cur - 1; if (isBg[n] && !connected[n]) { connected[n] = true; q.Enqueue(n); } }
                if (cx < w - 1) { int n = cur + 1; if (isBg[n] && !connected[n]) { connected[n] = true; q.Enqueue(n); } }
            }

            int removed = 0, edge = 0;
            for (int i = 0; i < pixelCount; i++) {
                if (connected[i]) {
                    px[i * 4 + 3] = 0;
                    removed++;
                } else {
                    int cy = i / w;
                    int cx = i % w;
                    bool isEdge = false;
                    if (cy > 0 && connected[i - w]) isEdge = true;
                    else if (cy < h - 1 && connected[i + w]) isEdge = true;
                    else if (cx > 0 && connected[i - 1]) isEdge = true;
                    else if (cx < w - 1 && connected[i + 1]) isEdge = true;

                    if (isEdge) {
                        px[i * 4 + 3] = 200;
                        edge++;
                    } else {
                        px[i * 4 + 3] = 255;
                    }
                }
            }
            Console.WriteLine("  removed=" + removed + " edge=" + edge);

            using (Bitmap outBmp = new Bitmap(w, h, PixelFormat.Format32bppArgb)) {
                BitmapData outData = outBmp.LockBits(rect, ImageLockMode.WriteOnly, PixelFormat.Format32bppArgb);
                System.Runtime.InteropServices.Marshal.Copy(px, 0, outData.Scan0, pixelCount * 4);
                outBmp.UnlockBits(outData);
                string tmpPath = outputPath + ".tmp.png";
                outBmp.Save(tmpPath, ImageFormat.Png);
                // Ensure disposed before file operation
                GC.Collect();
                GC.WaitForPendingFinalizers();
                if (File.Exists(outputPath)) File.Delete(outputPath);
                File.Move(tmpPath, outputPath);
            }
        }
    }
}
