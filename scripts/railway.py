"""A small, hand-composed relief print. Each pass has its own ink and can be moved separately."""
import math
import random

from PIL import ImageDraw


def paint(layer, part, palette, seed):
    rng = random.Random(f"{seed}:{part}")
    w, h = layer.size
    sx, sy = w / 1000, h / 1400
    draw = ImageDraw.Draw(layer)

    def xy(x, y):
        return round(x*sx), round(y*sy)

    def polygon(points, col):
        draw.polygon([xy(*p) for p in points], palette[col])

    def stroke(points, color, width=1):
        draw.line([xy(*p) for p in points], palette[color], max(1, round(width*sx)))

    def rect(x, y, x2, y2, col):
        draw.rectangle([xy(x, y), xy(x2, y2)], palette[col])

    def ridge(points, tone, amplitude, ink, hatch):
        # Subdivide a skyline into broken ridgelines. Hatching changes with its slope.
        for _ in range(6):
            dense = [points[0]]
            for (x,y),(a,b) in zip(points, points[1:]):
                dense.extend([((a+x)*.5, (b+y)*.5+rng.uniform(-1, 1)*amplitude), (a,b)])
            amplitude *= .59
            points = dense
        polygon(points+[(1020,1410),(-20,1410)], tone)
        if not hatch:
            return
        for i,(x,y) in enumerate(points[::2]):
            dx = 1 if i % 100 > 40 else -1
            for _ in range(rng.randint(0, 4)):
                a = rng.uniform(1, hatch)
                b = rng.uniform(1, 31)
                stroke([(x+dx*a,y+a), (x+dx*(a+b), y+a+b*1.48)], ink, rng.uniform(.3,1.9))

    def pine(x,y,l,tone):
        drift = rng.uniform(-.13,.13)
        stroke([(x,y),(x+drift*l,y-l)],tone,l*.016)
        for j in range(2,28):
            v = j/31
            offset = drift*l*(1-v)
            oy = y-(1-v)*l
            for direction in (-1,1):
                extent = (v+.1)*l*rng.uniform(.095,.25)*direction
                vertex = [(x+offset,oy-l*.08)]
                for p in range(8):
                    u = p/7
                    vertex.append((x+offset+extent*u, oy+l*(rng.uniform(-.049,.036)+.105*u**.6)))
                vertex.extend([(x+offset+extent*.49,oy+.094*l),(x+offset,oy+l*.12)])
                polygon(vertex, tone)

    if part == "sun":
        draw.ellipse([xy(357,118),xy(921,682)],palette["sun"])
        for _ in range(220):
            y = rng.uniform(305,650)
            x = rng.uniform(274,952)
            length = rng.uniform(5,145)*((y-305)/330)**2
            if math.hypot(x-639,y-400)+length < 282:
                stroke([(x,y),(x+length,y)],"paper",rng.uniform(.2,1.7))
    elif part == "peaks":
        ridge([(-18,593),(132,566),(253,602),(356,532),(472,554),(637,399),
               (689,456),(723,440),(876,562),(1020,489)],"distant",20,"sun",42)
        ridge([(-20,722),(244,610),(378,709),(561,584),(638,611),
               (809,511),(956,599),(1020,561)],"slate",21,"distant",60)
        for i in range(93):
            y = rng.uniform(632,745)
            x = rng.uniform(140,890)
            if abs(x-572) < 291:
                stroke([(x,y),(x+rng.uniform(15,129),y-2)],"distant",rng.uniform(.4,3))
    elif part == "valley":
        ridge([(-12,581),(107,621),(229,709),(337,691),(534,778),
               (781,665),(1020,553)],"pines",19,"slate",71)
        ridge([(-20,712),(132,732),(274,809),(420,807),(561,890),
               (711,776),(1003,685)],"deep",18,"pines",93)
        # A river appears and disappears along the valley floor.
        for y in range(881,1399,2):
            t = (y-881)/518
            x = 546+math.sin(16*t)*109*t+math.sin(9*t)*77*t
            r = (t+.045)*129
            x += rng.gauss(0,9*t)
            stroke([(x-r,y),(x+r,y)],"slate",3)
            for _ in range(4):
                a = rng.uniform(x-r,x+r)
                stroke([(a,y),(a+1+rng.random()*r*.5,y)], rng.choice(["distant","deep","pines"]),1)
    elif part == "bridge":
        for x in range(-110, 1070, 151):
            # Span of a masonry arch. Open beneath the deck so the valley still shows.
            arc = [(x+75-64*math.cos(i*math.pi/64),1081-101*math.sin(i*math.pi/64))
                   for i in range(65)]
            polygon([(x,936),(x,1405),(x+11,1405),*arc,(x+139,1405),
                     (x+152,1405),(x+152,936)],"ink")
            stroke(arc[:32],"pines",4)
            stroke([(x+10,1080),(x+10,1400)],"pines",4)
            for j in range(1,18):
                stroke([(x+1,967+16*j),(x+10,967+16*j)],"deep",1)
        rect(0,934,1000,947,"ink")
        stroke([(0,947),(1000,947)],"slate",2)
        for x in range(3,1018,14):
            stroke([(x,920),(x,934)],"ink",1)
        stroke([(0,919),(1000,919)],"ink",1)
    elif part == "train":
        for i in range(3):
            x = 265+154*i
            rect(x+3,913,x+144,933,"ink")
            if i < 2:
                rect(x+148,892,x+154,913,"ink")
            polygon([(x,886),(x+7,878),(x+137,878),(x+151,886),
                     (x+151,922),(x,922)],"scarlet")
            rect(x+5,878,x+140,882,"sun")
            rect(x,910,x+149,913,"light")
            for j in range(8):
                a = x+9+17*j
                rect(a,889,a+11,901,"light" if j!=2 else "distant")
                if rng.random() < .4:
                    draw.ellipse([xy(a+4,895),xy(a+8,899)],palette["ink"])
                    rect(a+3,899,a+9,901,"ink")
            rect(x,915,x+149,921,"distant")
            for j in (4, 125):
                rect(x+j,885,x+j+17,917,"deep")
                rect(x+j+1,887,x+j+15,916,"scarlet")
                for start in (3, 9):
                    rect(x+j+start,890,x+j+start+4,903,"sun")
            for j in (21,111):
                draw.ellipse([xy(x+j,923),xy(x+j+10,933)],palette["ink"])
            if i != 1:
                stroke([(x+44,878),(x+33,869),(x+48,858),(x+67,858)],"ink",2)
        for x in range(100,1000,223):
            stroke([(x,825),(x,938)],"ink",3.2)
            stroke([(x-11,837),(x+27,837),(x,849)],"ink",1.6)
            stroke([(x-13,858),(x+22,858)],"ink",1.8)
            arc = [(x+223*s/50,837+12*math.sin(s*math.pi/50)) for s in range(51)]
            stroke(arc,"ink",1.3)
        stroke([(0,857),(1000,857)],"ink",1.15)
        stroke([(0,837),(48,844),(100,837)],"ink",1)
        rect(724,900,731,903,"light")
    elif part == "woods":
        for _ in range(100):
            x=rng.choice([rng.uniform(-15,230),rng.uniform(765,1015)])
            y=850+min(x,1000-x)*.81+rng.uniform(-22,35)
            pine(x,y,rng.uniform(36,159),"ink")
        ridge([(-20,757),(125,900),(252,990),(325,1200),(468,1310),(667,1303),
               (820,1033),(870,949),(1015,802)],"ink",27,"deep",119)
        for i in range(36):
            x=rng.uniform(-30,1020)
            y=1045+400*math.sin(x*.00314)
            pine(x,y,rng.uniform(69,248),"ink")
        for x,y,l in [(107,1258,370),(42,1270,544),(963,1146,466),(909,1190,300)]:
            pine(x,y,l,"ink")
    elif part == "flock":
        for x,y,r in [(338,321,1.14),(381,305,.94),(412,308,.6),
                      (423,279,.6),(474,271,.5),(507,239,.31)]:
            polygon([(x+r*a,y+r*b) for a,b in
                     [(-17,-9),(-7,-6),(0,0),(9,-12),(19,-14),(9,-9),
                      (2,1),(0,5),(-8,-3)]],"ink")
    else:
        raise ValueError(f"Unknown rail layer: {part}")
