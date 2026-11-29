import json, pathlib, urllib.request, urllib.parse, re, subprocess
from PIL import Image, ImageOps
import cairosvg
root=pathlib.Path('.')
out=root/'assets'/'branding'
out.mkdir(parents=True,exist_ok=True)
for name,w,h in [('icon-192',192,192),('icon-512',512,512),('apple-touch-icon',180,180),('instagram-profile',1080,1080),('facebook-profile',800,800),('x-profile',400,400)]:
    cairosvg.svg2png(url='assets/brand-mark.svg',write_to=str(out/(name+'.png')),output_width=w,output_height=h)
for name,w,h in [('facebook-cover',1640,624),('x-cover',1500,500),('social-share',1200,630),('instagram-post',1080,1080)]:
    cairosvg.svg2png(url='assets/social-cover.svg',write_to=str(out/(name+'.png')),output_width=w,output_height=h)
print('Generated',len(list(out.glob('*.png'))),'PNG assets')
