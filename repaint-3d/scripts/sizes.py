# python sizes.py <sheet.png> <painted.png>: is the painting the shape of the sheet it was painted over?
# Every tool resizes a painting to its sheet's size, so another size with the same proportions is
# fine (it is only said). Other proportions (a square for a 3:2 sheet) mean the painter cropped or
# squeezed the picture, and no paint from it will sit on the model: exit code 1.
import sys
from PIL import Image

a, b = Image.open(sys.argv[1]).size, Image.open(sys.argv[2]).size
name = sys.argv[2].rsplit('/', 1)[-1]
if abs(a[0] / a[1] - b[0] / b[1]) > 0.02 * a[0] / a[1]:
    print(f'{name} is {b[0]} x {b[1]} but its sheet is {a[0]} x {a[1]}: another shape, so the paint cannot be placed. '
          f'Have it painted again at exactly {a[0]} x {a[1]} (move this one away first).')
    sys.exit(1)
if a != b:
    print(f'{name} is {b[0]} x {b[1]}, its sheet {a[0]} x {a[1]}: the same shape, it is resized to fit')
