import math
def s2l(c):
    c/=255.0
    return c/12.92 if c<=0.04045 else ((c+0.055)/1.055)**2.4
def l2s(c):
    c = 12.92*c if c<=0.0031308 else 1.055*(c**(1/2.4))-0.055
    return c*255.0
def rgb_to_oklch(r,g,b):
    r,g,b=s2l(r),s2l(g),s2l(b)
    l=0.4122214708*r+0.5363325363*g+0.0514459929*b
    m=0.2119034982*r+0.6806995451*g+0.1073969566*b
    s=0.0883024619*r+0.2817188376*g+0.6299787005*b
    l,m,s=[x**(1/3) if x>=0 else -((-x)**(1/3)) for x in (l,m,s)]
    L=0.2104542553*l+0.7936177850*m-0.0040720468*s
    a=1.9779984951*l-2.4285922050*m+0.4505937099*s
    bb=0.0259040371*l+0.7827717662*m-0.8086757660*s
    C=math.hypot(a,bb);h=math.degrees(math.atan2(bb,a))%360
    return L,C,h
def oklch_to_rgb_lin(L,C,h):
    a=C*math.cos(math.radians(h));b=C*math.sin(math.radians(h))
    l=L+0.3963377774*a+0.2158037573*b
    m=L-0.1055613458*a-0.0638541728*b
    s=L-0.0894841775*a-1.2914855480*b
    l,m,s=l**3,m**3,s**3
    r=4.0767416621*l-3.3077115913*m+0.2309699292*s
    g=-1.2684380046*l+2.6097574011*m-0.3413193965*s
    bl=-0.0041960863*l-0.7034186147*m+1.7076147010*s
    return r,g,bl
def in_gamut(L,C,h):
    return all(-1e-4<=x<=1+1e-4 for x in oklch_to_rgb_lin(L,C,h))
def oklch_to_rgb(L,C,h):
    lo,hi=0.0,C
    if not in_gamut(L,C,h):
        for _ in range(30):
            mid=(lo+hi)/2
            if in_gamut(L,mid,h): lo=mid
            else: hi=mid
        C=lo
    return tuple(max(0,min(255,round(l2s(max(0,min(1,x)))))) for x in oklch_to_rgb_lin(L,C,h))
