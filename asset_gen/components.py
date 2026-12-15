"""Component models for the curriculum expansion. Coordinates are millimetres.

Models remain drafts until component-specific visual and subject review.
"""
import numpy as np
from render3d import v3, MAT_PLASTIC, MAT_METAL


def box(pid, center, half, material=MAT_PLASTIC):
    return dict(kind="box", id=pid, c=v3(*center), h=v3(*half), mat=material)




def tube(pid, a, b, radius, material=MAT_METAL):
    a,b=v3(*a),v3(*b)
    direction=(b-a)/np.linalg.norm(b-a)
    helper=v3(0,0,1) if abs(direction[2])<.9 else v3(1,0,0)
    x=np.cross(direction,helper);x/=np.linalg.norm(x)
    basis=np.stack([x,direction,np.cross(x,direction)],axis=1)
    return dict(kind='tube',id=pid,c=(a+b)/2,h=np.abs(b-a)/2+radius,
                r=radius,hh=float(np.linalg.norm(b-a)/2),basis=basis,mat=material)


def prism(pid, polygon, back, front, material=MAT_PLASTIC):
    """Convex counter-clockwise XY outline extruded along Z."""
    points=np.asarray(polygon,dtype=np.float32)
    planes=[(v3(0,0,1),front),(v3(0,0,-1),-back)]
    for a,b in zip(points,np.roll(points,-1,axis=0)):
        edge=b-a;normal=v3(edge[1],-edge[0],0);normal/=np.linalg.norm(normal)
        planes.append((normal,float(normal[0]*a[0]+normal[1]*a[1])))
    lo=np.r_[points.min(axis=0),back];hi=np.r_[points.max(axis=0),front]
    return dict(kind='convex',id=pid,c=(hi+lo)/2,h=(hi-lo)/2,planes=planes,mat=material)


def fuse(cutaway=False):
    # 2022 Littelfuse ATOF outline: 19.1 x 18.8 x 5.1 mm;
    # exposed blade length 6.5, width 4.1, thickness 0.65.
    # Unspecified inner geometry is illustrative, never a calibration model.
    parts = [
        box("body", (0,17.55,0), (9.55,1.25,2.55)),
        box("body", (-8.55,11.4,0), (.7,4.9,1.85)),
        box("body", (8.55,11.4,0), (.7,4.9,1.85)),
        box("body", (0,6.9,0), (8.55,.4,1.85)),
        prism("body",[(-8.55,6.5),(8.55,6.5),(9.15,7.4),(9.15,16.3),(-9.15,16.3),(-9.15,7.4)],-1.95,-1.45),
    ]
    if not cutaway:
        parts.append(prism("body",[(-8.55,6.5),(8.55,6.5),(9.15,7.4),(9.15,16.3),(-9.15,16.3),(-9.15,7.4)],1.45,1.95))
    for pid,x in [("blade_L",-5.2),("blade_R",5.2)]:
        parts.append(prism(pid,[(x-1.65,0),(x+1.65,0),(x+2.05,.4),(x+2.05,15.6),(x-2.05,15.6),(x-2.05,.4)],-.325,.325,MAT_METAL))
        # Exposed top test points remain connected to the stamped conductor.
        parts.append(box(pid,(x,17.2,0),(.6,1.61,.325),MAT_METAL))
    # Narrow curved link joins the two conductors, following the datasheet photo.
    # It has no asserted rating or melting behaviour; body is unrated neutral black.
    points=[(float(x),float(8.4+4.2*np.exp(-(x/1.35)**2)),0) for x in np.linspace(-3.25,3.25,33)]
    for a,b in zip(points,points[1:]):
        parts.append(tube('element',a,b,.16))
    return parts




MODELS = {
    "fuse_blade_std": {
        "title_en":"Standard blade fuse", "title_ur":"بلیڈ فیوز",
        "variant":"ATOF outline, illustrative unrated cutaway",
        "curriculum_node":"AE/devices/fuse", "build":fuse,
        "camera_target":[0,9.4,0], "distance":55, "elevation":16,
        "hero_azimuth":22,
        "parts":{
            "body": ["Housing", "خول"],
            "blade_L": ["Left blade", "بایاں بلیڈ"],
            "blade_R": ["Right blade", "دایاں بلیڈ"],
            "element": ["Fusible link", "پگھلنے والا رابطہ"],
        },
        "sources":[{
            "url":"https://robu-prod-media.s3.ap-south-1.amazonaws.com/uploads/2024/06/2137129.0.pdf",
            "publisher":"Littelfuse", "document":"ATOF Blade Fuses, revised 2022-08-18",
            "pages":[1,2], "basis":"External outline dimensions and photographed component form",
            "local_reference":".cache/visual-references/atof.pdf",
        }],
        "limitations":[
            "Inner link profile is illustrative; not an exact manufactured amperage variant.",
            "Opaque housing is used to distinguish exterior from sectioned view; no colour/rating lesson is implied.",
            "Not a wiring, replacement, rating-selection or safety procedure.",
        ],
    }
}
