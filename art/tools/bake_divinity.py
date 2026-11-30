"""Apply the three divine paint schemes to the approved Alcas drawings without moving the figure.

Six traced material masks (160 x 128) are also the guides for the existing motion strips.
Pick the closest facing and transport its labels to each painted in-between with optical flow.
"""
import argparse
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps

import fire_materials as fire
from bake_motion import SPEAR_GUIDES, between, prepare
from bake_player_falls import bake as bake_fall, shield_layer
from bake_raider_throw import bake as bake_throw

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "art/originals"
PIXEL = ROOT / "prototype/art/pixel"
KEYS = (0, 1, 13)
# Cloak, spear, shield ellipse, wrist cord and visible eye. Front row then back row.
TRACES = [
    ([(75,51),(81,47),(89,45),(99,51),(104,63),(101,80),(94,71),(84,62),(76,67),(72,65)],
     [(57,30),(68,45),(69,55),(74,66),(70,67),(61,47)],(92,73,8,14),(73,64),(80,43)),
    ([(68,52),(75,48),(84,46),(95,54),(105,66),(107,80),(92,74),(79,64),(69,70),(66,64)],
     [(53,35),(61,45),(62,53),(69,65),(66,68),(56,49)],(87,73,8,14),(68,66),(73,44)),
    ([(90,43),(97,42),(106,48),(117,56),(125,71),(117,73),(106,68),(101,54),(91,64),(84,66)],
     [(36,107),(44,98),(64,84),(74,76),(74,80),(49,99)],(102,74,8,14),(70,82),(83,49)),
    ([(69,49),(77,46),(86,53),(88,66),(92,80),(84,87),(60,95),(57,88),(61,68)],
     [(102,31),(100,44),(95,48),(90,65),(88,63),(94,44)],None,(90,61),None),
    ([(69,49),(77,47),(84,58),(87,68),(76,79),(54,99),(54,86),(60,71)],
     [(110,37),(109,44),(102,50),(95,75),(93,76),(100,48)],None,(93,71),None),
    ([(68,53),(79,50),(83,54),(78,68),(77,80),(68,87),(47,91),(48,80),(58,68)],
     [(119,39),(115,45),(103,50),(98,54),(94,53),(105,46)],None,(101,52),None),
]
cv2.setNumThreads(1)


def labels(index, scale=1, shield=True):
    cloak,spear,disk,cord,eye=TRACES[index]
    skirt=[
        [(76,69),(87,68),(90,82),(85,90),(74,87),(73,82)],
        [(71,69),(83,69),(88,80),(81,88),(67,87)],
        [(86,66),(102,66),(111,80),(105,88),(78,82)],
        [(76,76),(87,76),(90,84),(84,91),(72,92)],
        [(70,74),(84,67),(83,80),(73,89),(65,89)],
        [(64,74),(77,66),(86,77),(80,88),(66,93),(60,86)],
    ][index]
    mask=np.zeros((128*scale,160*scale),np.uint8)
    cv2.fillPoly(mask,[np.array(skirt,np.int32)*scale],6)
    for role,shape in enumerate((cloak,spear),1):
        cv2.fillPoly(mask,[np.array(shape,np.int32)*scale],role)
    if shield and disk:
        x,y,rx,ry=disk
        cv2.ellipse(mask,(x*scale,y*scale),(rx*scale,ry*scale),0,0,360,3,-1)
    cv2.circle(mask,tuple(v*scale for v in cord),scale+scale//2,4,-1)
    if eye:
        cv2.circle(mask,tuple(v*scale for v in eye),max(0,scale-1),5,-1)
    return mask


def paint(pic, mask, tier, scale=1):
    data=np.array(pic)
    rgb=data[:,:,:3].astype(np.float32)
    inside=data[:,:,3]>60
    lum=rgb @ np.array([.299,.587,.114],np.float32)
    cloth=(mask==1)&inside
    metal=(mask==2)&inside
    disk=(mask==3)&inside
    def erode(m,n):
        return cv2.erode(m.astype(np.uint8),np.ones((n,n),np.uint8)).astype(bool)
    hem=cloth & ~erode(cloth,3*scale) & (lum>45)
    # Break the upper seam in shadow; let the lower edge catch the light.
    above=np.roll(cloth,2*scale,axis=0)
    hem &= above | (lum>110)
    def glaze(selection,stops,levels=(0,48,96,160,223,255)):
        for c in range(3):
            rgb[:,:,c][selection]=np.interp(lum[selection],levels,[v[c] for v in stops])
    blue=[(15,19,32),(22,39,59),(35,72,109),(54,112,158),(112,171,204),(186,219,231)]
    gold=[(37,28,27),(89,61,35),(155,107,49),(218,167,84),(252,221,152),(255,242,203)]
    if tier==1:
        # These are the visible woven band and blade, traced separately from the
        # cloak, shaft and facial features used by the higher stages.
        # The woven hem sits in the ochre's middle tones (luminance 75-130), so its levels are
        # spread over that span: the folds keep their shadow instead of one flat cyan.
        glaze(cloth,[(8,28,60),(16,58,112),(30,110,178),(80,170,222),(160,218,242),(200,238,250)],(0,60,90,120,180,255))
        glaze(metal,[(47,90,112),(78,139,163),(135,195,216),(193,234,244),(232,251,255),(249,255,255)])
    else:
        if tier==3:
            glaze(inside,[(21,23,34),(59,56,65),(112,112,127),(184,183,191),(236,235,231),(251,249,240)])
        glaze(cloth,blue)
        if tier==3: glaze(disk | ((mask==6)&inside),blue)
        rim=disk & ~erode(disk,4*scale+1)
        glaze(hem|metal|rim,gold)
        edge=inside & ~erode(inside,2*scale+1)
        lit=edge & ((lum>60) & (np.roll(inside,scale,axis=1)==False))
        rgb[lit]=rgb[lit]*.69+np.array([236,226,200])*.31
        if tier==3:
            # A flecked filament branches along the outer edge of the spearhead.
            y,x=np.indices(metal.shape)
            thread=metal & ~erode(metal,2*scale+1) & (((x+2*y)//(4*scale))%3!=0)
            rgb[thread]=[243,239,214]
            rgb[(mask==4)&inside]=[156,51,38]
            # Marble alone reads as a statue at battle size: close the whole figure in a
            # line of gold, as the gilding on a cult image, leaving the wrist cord warm and the spear its lightning.
            gilt=edge & (mask!=4) & ~metal
            rgb[gilt]=rgb[gilt]*.25+np.array([240,196,104])*.75
    if tier != 1:
        rgb[(mask==5)&inside]=[143,206,235] if tier<3 else [252,247,221]
    data[:,:,:3]=np.clip(rgb,0,255).astype(np.uint8)
    return Image.fromarray(data)


def gray(pic):
    a=np.asarray(pic)
    return (cv2.cvtColor(a[:,:,:3],cv2.COLOR_RGB2GRAY)* (a[:,:,3]>.5)).astype(np.uint8)


class MaterialBank:
    """Match a drawing to a registered key, then move its labels onto the drawing."""

    def __init__(self, refs):
        self.refs = refs
        self.samples = np.asarray([cv2.resize(g, (40,32), interpolation=cv2.INTER_AREA)
                                   for g, _ in refs], np.float32)
        self.flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
        self.y, self.x = np.mgrid[:128,:160].astype(np.float32)

    def match(self, g):
        small = cv2.resize(g, (40,32), interpolation=cv2.INTER_AREA)
        ref, mask = self.refs[np.argmin(((self.samples-small)**2).mean(axis=(1,2)))]
        delta = self.flow.calc(g, ref, None)
        return cv2.remap(mask, self.x+delta[:,:,0], self.y+delta[:,:,1], cv2.INTER_NEAREST)


class FirePaint:
    def __init__(self, original, base):
        actors = [[], []]
        directions = []
        braced = []
        self.heads = []
        for key in fire.KEYS:
            name, col, row = key
            with Image.open(PIXEL / "hero" / (name + ".png")) as atlas:
                box = (160*col, 128*row, 160*(col+1), 128*(row+1))
                g = gray(atlas.crop(box).convert("RGBA"))
            mask = fire.labels(key)
            directions.extend([(g, mask), (cv2.flip(g,1), cv2.flip(mask,1))])
            if name == "actors":
                actors[row].append((g, mask))
            if key in (("turns",0,1),("guard",23,1),("block",14,1)):
                braced.append((g,mask))
        self.directions = MaterialBank(directions)
        self.braced = {}
        for side in (1,2,6,7):
            refs = []
            for g,mask in braced:
                # Match the same foreshortening and mirror as the mortal block.
                if side in (2,6):
                    scaled = []
                    for plane in (g,mask):
                        out = np.zeros_like(plane)
                        out[:,10:151] = Image.fromarray(plane).resize((141,128),Image.Resampling.NEAREST)
                        scaled.append(out)
                    g,mask = scaled
                if side in (6,7):
                    g,mask = cv2.flip(g,1),cv2.flip(mask,1)
                refs.append((g,mask))
            self.braced[side] = MaterialBank(refs)
        with Image.open(PIXEL / "hero/turns.png") as turns:
            for row,(x,y) in enumerate(fire.TURN_HEADS):
                self.heads.append(gray(turns.crop((x-6,128*row+y-7,x+7,128*row+y+7))))
        self.actors = {}
        self.motion = {}
        bodies, shields = [], []
        for side in (0,1):
            bank = MaterialBank(actors[side])
            poses = []
            for col in range(base.width//160):
                key = ("actors",col,side)
                box = (160*col,128*side,160*(col+1),128*(side+1))
                g = gray(base.crop(box))
                mask = fire.labels(key) if key in fire.KEYS else bank.match(g)
                fire.keep_head(mask,fire.HEADS[side][col])
                raw = original.crop(tuple(v*2 for v in box))
                # Preserve the alpha used by the mortal body before the separate
                # shield is composited. It determines limb contacts in the fall.
                alpha = np.asarray(raw)[:,:,3] >= 76
                coverage = alpha.reshape(128,2,160,2).sum((1,3)) >= 2
                body = np.zeros((128,160,4),np.uint8)
                body[:,:,0] = mask
                body[:,:,3] = coverage.astype(np.uint8)*255
                plate = Image.fromarray(body)
                shield = shield_layer(plate, -1 if side else 1)
                if col == 0:
                    bodies.append(plate)
                    blank = Image.new("RGBA",shield.size)
                    blank.putalpha(shield.getchannel("A"))
                    shields.append(blank)
                # Warp only material IDs using the same correspondence as the
                # unshielded mortal painting. Its shaded head supplies the flow.
                rgba, grayscale = prepare(raw)
                stencil = cv2.resize(mask,(320,256),interpolation=cv2.INTER_NEAREST)
                rgba[:,:,0] = (stencil==1)*rgba[:,:,3]
                rgba[:,:,1] = (stencil==2)*rgba[:,:,3]
                rgba[:,:,2] = 0
                poses.append((rgba,grayscale))
                if side == 0:
                    mask[np.asarray(shield)[:,:,3]>0] = 0
                self.actors[col,side] = mask
            self.build_motion(poses,side)
        self.fall = np.asarray(bake_fall(bodies,shields))[:,:,0]

    def build_motion(self, poses, side):
        landmarks = SPEAR_GUIDES[side]
        for pair,(a,b) in enumerate(fire.MOTION):
            guides = (landmarks[a],landmarks[b]) if a in landmarks and b in landmarks else None
            for k,frame in enumerate(between(poses[a],poses[b],guides)):
                pixels = cv2.resize(np.array(frame),(160,128),interpolation=cv2.INTER_AREA)
                mask = np.zeros((128,160),np.uint8)
                mask[pixels[:,:,0]>=115] = 1
                mask[pixels[:,:,1]>=90] = 2
                t = k/8
                center = (1-t)*np.array(fire.HEADS[side][a])+t*np.array(fire.HEADS[side][b])
                fire.keep_head(mask,center)
                if side == 0:
                    shield = shield_layer(Image.fromarray(pixels),1)
                    mask[np.asarray(shield)[:,:,3]>0] = 0
                idx = pair*8+k
                self.motion[idx%16,side*7+idx//16] = mask

    def mask(self, name, col, row, g):
        if name == "actors":
            return self.actors[col,row]
        if name == "motion":
            return self.motion[col,row]
        if name == "fall":
            return self.fall[row*128:(row+1)*128,col*160:(col+1)*160]
        if name in ("guard","block") and row in self.braced:
            # The shield rises independently of the shoulder. Track this clip
            # against its own shield-up drawings to keep the bronze face clear.
            return self.braced[row].match(g)
        mask = self.directions.match(g)
        # Guard and recoil translate the head within its facing. Register the
        # mortal head locally; a shaft crossing the hair stays behind the face.
        x,y = fire.TURN_HEADS[row]
        if name == "turns":
            t = col/8
            return fire.keep_head(mask,(1-t)*np.array((x,y))+t*np.array(fire.TURN_HEADS[(row+1)%8]))
        region = g[y-15:y+19,x-18:x+19]
        scores = cv2.matchTemplate(region,self.heads[row],cv2.TM_CCOEFF_NORMED)
        _,_,_,(dx,dy) = cv2.minMaxLoc(scores)
        return fire.keep_head(mask,(x-12+dx,y-8+dy))


def main(tiers):
    original=Image.open(ROOT/"prototype/art/original/actors/hero.png").convert("RGBA")
    base=Image.open(PIXEL/"hero/actors.png").convert("RGBA")
    sheets={tier: Image.new("RGBA",(1536,1024)) for tier in tiers}
    examples=[]
    for side in range(2):
        for col,key in enumerate(KEYS):
            i=side*3+col
            box=(key*320,side*256,(key+1)*320,(side+1)*256)
            src=original.crop(box)
            # The approved pixel bake composites the round shield over the old
            # spear drawing. Lift that same shield onto the matching source key.
            if TRACES[i][2]:
                native_box=tuple(v//2 for v in box)
                shield=base.crop(native_box)
                keep=(labels(i)==3).astype(np.uint8)*np.asarray(shield)[:,:,3]
                shield.putalpha(Image.fromarray(keep))
                src.alpha_composite(shield.resize(src.size,Image.Resampling.LANCZOS))
            for tier,sheet in sheets.items():
                mask = fire.labels(("actors",key,side),2) if tier==1 else labels(i,2)
                plate=ImageOps.mirror(paint(src,mask,tier,2))
                plate=plate.resize((544,435),Image.Resampling.LANCZOS)
                sheet.alpha_composite(plate,(col*512-16,side*512+37))
            g=gray(base.crop(tuple(v//2 for v in box)))
            for k,m in ((g,labels(i)),(np.fliplr(g),np.fliplr(labels(i)))):
                examples.append((np.ascontiguousarray(k),np.ascontiguousarray(m)))
    for tier,sheet in sheets.items(): sheet.save(ART/f"hero-tier{tier}.png")
    divine_bank = MaterialBank(examples) if any(tier!=1 for tier in tiers) else None
    fire_paint = FirePaint(original,base) if 1 in tiers else None
    for source in sorted((PIXEL/"hero").glob("*.png")):
        active = list(tiers)
        if source.stem == "throw" and 1 in active:
            # The grapple is rendered from keys 0, 3 and 4 of the finished actor
            # sheet. Reuse that animation so its face and shield follow the base.
            bake_throw(PIXEL/"hero-tier1", hero=True)
            active.remove(1)
        if not active:
            continue
        src=Image.open(source).convert("RGBA")
        results={tier: Image.new("RGBA",src.size) for tier in active}
        for y in range(0,src.height,128):
            for x in range(0,src.width,160):
                cell=src.crop((x,y,x+160,y+128))
                if not cell.getchannel("A").getbbox():continue
                g=gray(cell)
                shared = divine_bank.match(g) if any(t!=1 for t in active) else None
                for tier,sheet in results.items():
                    mask = fire_paint.mask(source.stem,x//160,y//128,g) if tier==1 else shared
                    sheet.paste(paint(cell,mask,tier),(x,y))
        for tier,sheet in results.items():
            folder=PIXEL/f"hero-tier{tier}"
            folder.mkdir(exist_ok=True)
            sheet.save(folder/source.name,compress_level=4)
        print(source.name,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tier", type=int, choices=(1, 2, 3), help="bake one divine stage")
    tier = parser.parse_args().tier
    main([tier] if tier else (1, 2, 3))
