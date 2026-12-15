"""Aturan hitung awal sebagai pembanding hasil akhir."""
from dataclasses import dataclass

import cv2
import numpy as np
from scipy import ndimage as ndi

from app.vision import background_surface

CLASSES = 'ABCD'
ORANGE_REFERENCE_RADIUS = 18
# Arah warna dan luas acuan berasal dari foto satu jenis obat.
ANGLES = np.deg2rad([-22., 147., 57., 162.])
DIRECTIONS = np.stack((np.cos(ANGLES), np.sin(ANGLES)), axis=1).astype(np.float32)
CAPSULE_AREA = {'A': 2350, 'D': 1640}
D_GAP_MIN_AREA = .06 * CAPSULE_AREA['D']
PINK_CHROMA_OFFSET = 44
PINK_TIP_AREA = 870
PINK_MIN_AREA = 370
KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
CONNECTIVITY = np.ones((3, 3), dtype=np.uint8)
PALETTE = {'A': (141, 33, 176), 'B': (34, 109, 26),
           'C': (18, 94, 204), 'D': (147, 107, 14)}


@dataclass
class Region:
    label: str
    count: int
    contour: np.ndarray
    center: tuple[int, int]
    review: bool


def masks_by_color(roi):
    small = cv2.resize(roi, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(cv2.GaussianBlur(small, (3, 3), 0), cv2.COLOR_BGR2LAB)
    delta = lab.astype(np.float32) - background_surface(lab.astype(np.float32))
    chroma = delta[:, :, 1:]
    closest = np.argmax(chroma @ DIRECTIONS.T, axis=2)
    strength = np.linalg.norm(chroma, axis=2)
    usable = (strength >= 11) & ((delta[:, :, 0] < -13) | (strength >= 20))
    usable[:4] = usable[-4:] = False
    usable[:, :4] = usable[:, -4:] = False
    return small, lab, {label: usable & (closest == i) for i, label in enumerate(CLASSES)}


def capsule_gaps(cleaned, filled):
    """Buang celah alas yang luasnya minimal 6% dari satu kapsul hijau."""
    holes, _ = ndi.label(filled & (cleaned == 0))
    excluded = np.bincount(holes.ravel()) >= D_GAP_MIN_AREA
    excluded[0] = False
    return excluded[holes]


def capsule_regions(mask, label):
    cleaned = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, KERNEL)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, KERNEL, iterations=2)
    filled = ndi.binary_fill_holes(cleaned)
    components, _ = ndi.label(filled, structure=CONNECTIVITY)
    gaps = capsule_gaps(cleaned, filled) if label == 'D' else None
    nominal = CAPSULE_AREA[label]
    for number, bounds in enumerate(ndi.find_objects(components), 1):
        part = (components[bounds] == number).astype(np.uint8)
        gap_area = 0 if gaps is None else np.count_nonzero(gaps[bounds] & (part != 0))
        relative_area = (int(part.sum()) - gap_area) / nominal
        if relative_area < .42:
            continue
        contour = max(cv2.findContours(part, cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
        _, dimensions, _ = cv2.minAreaRect(contour)
        long, short = sorted(dimensions, reverse=True)
        if short < 8:
            continue
        count = max(1, round(relative_area))
        review = (count > 1 or gap_area > 0 or abs(relative_area - count) > .25
                  or not 1.32 <= long / short <= 3.5)
        offset = np.array([[[bounds[1].start, bounds[0].start]]], dtype=np.int32)
        global_contour = contour + offset
        moments = cv2.moments(global_contour)
        center = (round(moments['m10'] / moments['m00']),
                  round(moments['m01'] / moments['m00']))
        yield Region(label, count, global_contour, center, review)


def pink_capsule_regions(lab, mask):
    """Hitung kapsul merah muda dari luas ujung yang masih terlihat."""
    silhouette = list(capsule_regions(mask, 'A'))
    red_green = lab[:, :, 1]
    pink = mask & (red_green >= np.median(red_green) + PINK_CHROMA_OFFSET)
    closed = cv2.morphologyEx(pink.astype(np.uint8), cv2.MORPH_CLOSE, KERNEL, iterations=2)
    components, _ = ndi.label(ndi.binary_fill_holes(closed), structure=CONNECTIVITY)
    tips = []
    for number, bounds in enumerate(ndi.find_objects(components), 1):
        part = (components[bounds] == number).astype(np.uint8)
        area = int(part.sum())
        if area < PINK_MIN_AREA:
            continue
        contours, _ = cv2.findContours(part, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        offset = np.array([[[bounds[1].start, bounds[0].start]]], dtype=np.int32)
        contour = max(contours, key=cv2.contourArea) + offset
        moments = cv2.moments(contour)
        if not moments['m00']:
            continue
        center = (round(moments['m10'] / moments['m00']),
                  round(moments['m01'] / moments['m00']))
        units = max(1, round(area / PINK_TIP_AREA))
        tips.append(Region('A', units, contour, center, units > 1))
    if not tips:
        return silhouette

    for region in silhouette:
        inside = [tip for tip in tips
                  if cv2.pointPolygonTest(region.contour, tip.center, False) >= 0]
        if region.review or sum(tip.count for tip in inside) != region.count:
            for tip in inside:
                tip.review = True
    if sum(tip.count for tip in tips) != sum(region.count for region in silhouette):
        for tip in tips:
            tip.review = True
    return tips


def tablet_regions(lab, mask, label):
    if mask.sum() < 240:
        return
    channel = cv2.GaussianBlur(lab[:, :, 1 if label == 'B' else 0], (5, 5), 1)
    circles = cv2.HoughCircles(channel, cv2.HOUGH_GRADIENT, 1, 25,
                               param1=35, param2=12,
                               minRadius=13 if label == 'B' else 12, maxRadius=23)
    if circles is None:
        return
    for cx, cy, r in np.rint(circles[0]).astype(int):
        inner = max(4, round(.69 * r))
        if (cx-inner < 0 or cy-inner < 0 or cx+inner >= mask.shape[1]
                or cy+inner >= mask.shape[0]):
            continue
        coords = np.arange(-inner, inner+1)
        disk = coords[:, None] ** 2 + coords[None, :] ** 2 <= inner ** 2
        support = float(mask[cy-inner:cy+inner+1, cx-inner:cx+inner+1][disk].mean())
        if support < .53:
            continue
        contour = cv2.ellipse2Poly((cx, cy), (r, r), 0, 0, 360, 12).reshape(-1, 1, 2)
        yield Region(label, 1, contour, (int(cx), int(cy)), support < .73)


def orange_regions(lab, mask):
    """Cari tablet jingga yang terlewat karena tepi lingkarannya putus."""
    circles = list(tablet_regions(lab, mask, 'C'))
    yield from circles
    if not mask.any():
        return

    remaining = mask.astype(np.uint8)
    nominal_area = np.pi * ORANGE_REFERENCE_RADIUS ** 2
    for part in circles:
        radius = int(np.ptp(part.contour[:, 0, 0])) // 2
        cv2.circle(remaining, part.center, round(1.1 * radius), 0, -1)
    remaining = cv2.morphologyEx(remaining, cv2.MORPH_OPEN, KERNEL)
    _, labels, stats, centers = cv2.connectedComponentsWithStats(remaining)
    for number, (x, y, width, height, area) in enumerate(stats[1:], 1):
        if not .44 * nominal_area <= area <= 1.28 * nominal_area:
            continue
        cx, cy = np.rint(centers[number]).astype(int)
        if any(np.hypot(cx - part.center[0], cy - part.center[1]) < 1.55 * ORANGE_REFERENCE_RADIUS
               for part in circles):
            continue
        patch = (labels[y:y+height, x:x+width] == number).astype(np.uint8)
        distance = cv2.distanceTransform(np.pad(patch, 1), cv2.DIST_L2, 5)
        if distance.max() < .40 * ORANGE_REFERENCE_RADIUS:
            continue
        contours, _ = cv2.findContours(patch, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contour = max(contours, key=cv2.contourArea)
        hull_area = cv2.contourArea(cv2.convexHull(contour))
        if not hull_area or cv2.contourArea(contour) / hull_area < .72:
            continue
        contour += np.array([[[x, y]]], dtype=np.int32)
        yield Region('C', 1, contour, (int(cx), int(cy)), True)


def green_regions(lab, tablet_mask, capsule_mask):
    """Periksa tablet hijau terlebih dahulu, lalu hitung kapsul dari area yang tersisa."""
    green = tablet_mask | capsule_mask
    remaining = green.astype(np.uint8)
    # Ujung kapsul sering menghasilkan lingkaran yang lebih kecil.
    angle = np.linspace(0, 2 * np.pi, 36, endpoint=False)
    for part in tablet_regions(lab, green, 'B'):
        x, y = part.center
        radius = int(np.ptp(part.contour[:, 0, 0])) // 2
        if radius < 16:
            continue
        inner = max(4, round(.69 * radius))
        axis = np.arange(-inner, inner + 1)
        disk = axis[:, None] ** 2 + axis[None, :] ** 2 <= inner ** 2
        b_coverage = float(tablet_mask[y-inner:y+inner+1, x-inner:x+inner+1][disk].mean())
        if b_coverage < .73:
            continue
        yi = (y + np.rint((radius + 6) * np.sin(angle)).astype(int)).clip(0, green.shape[0] - 1)
        xi = (x + np.rint((radius + 6) * np.cos(angle)).astype(int)).clip(0, green.shape[1] - 1)
        # Piksel hijau di luar lingkaran membantu menyaring ujung kapsul.
        if b_coverage < .90 and green[yi, xi].mean() > .40:
            continue
        part.review = part.review or b_coverage < .90
        cv2.circle(remaining, part.center, radius + 1, 0, -1)
        yield part
    yield from capsule_regions(remaining, 'D')


def count_photo(roi):
    """Hitung objek yang terlihat dan tandai area yang perlu dicek ulang."""
    small, lab, masks = masks_by_color(roi)
    regions = pink_capsule_regions(lab, masks['A'])
    regions.extend(orange_regions(lab, masks['C']))
    regions.extend(green_regions(lab, masks['B'], masks['D']))
    return small, regions, np.logical_or.reduce(list(masks.values())).astype(np.uint8) * 255


def summarize(regions):
    return {label: sum(part.count for part in regions if part.label == label) for label in CLASSES}

