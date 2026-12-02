import cv2, numpy as np, sys
def grille(src, out, box=None, scale=1.0, pas=50, sous=10):
    im = cv2.imread(src)
    h, w = im.shape[:2]
    x0, y0, x1, y1 = box if box else (0, 0, w, h)
    crop = im[y0:y1, x0:x1].copy()
    crop = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    H, W = crop.shape[:2]
    ov = crop.copy()
    for gx in range((x0 // pas) * pas, x1 + 1, pas):
        if gx < x0: continue
        X = int((gx - x0) * scale)
        cv2.line(ov, (X, 0), (X, H), (0, 255, 255), 1)
        cv2.putText(ov, str(gx), (X + 2, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(ov, str(gx), (X + 2, H - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
    for gy in range((y0 // pas) * pas, y1 + 1, pas):
        if gy < y0: continue
        Y = int((gy - y0) * scale)
        cv2.line(ov, (0, Y), (W, Y), (255, 255, 0), 1)
        cv2.putText(ov, str(gy), (2, Y - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 0), 1, cv2.LINE_AA)
        cv2.putText(ov, str(gy), (W - 36, Y - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 0), 1, cv2.LINE_AA)
    out_img = cv2.addWeighted(ov, 0.55, crop, 0.45, 0)
    cv2.imwrite(out, out_img)
if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]
    box = tuple(map(int, sys.argv[3].split(','))) if len(sys.argv) > 3 and sys.argv[3] != '-' else None
    scale = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
    pas = int(sys.argv[5]) if len(sys.argv) > 5 else 50
    grille(src, out, box, scale, pas)
