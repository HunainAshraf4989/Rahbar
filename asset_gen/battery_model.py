"""Illustrative lead-acid battery model, based on retained manufacturer references."""
import numpy as np
from components import box
from render3d import MAT_METAL, v3


def cylinder(pid, center, radius, length, axis=1, material=MAT_METAL):
    half = [radius] * 3
    half[axis] = length / 2
    return dict(kind="cyl", id=pid, c=v3(*center), h=v3(*half),
                r=radius, hh=length / 2, axis=axis, mat=material)


def battery(cutaway=False):
    # Representative six-cell construction, not a dimensioned branded product.
    parts=[box('case',(0,3,0),(120,3,70)),
           box('case',(0,79,-67),(120,76,3)),
           box('case',(-117,79,0),(3,76,70)),
           box('case',(0,8,0),(123,3,73)),
           box('lid',(0,160,-59),(122,5,13))]
    if not cutaway:
        parts += [box('case',(0,79,67),(120,76,3)),
                  box('case',(117,79,0),(3,76,70)),
                  box('lid',(0,160,0),(122,5,72))]
    else:
        parts += [box('case',(0,16,67),(120,10,3)),box('case',(117,18,0),(3,12,70))]
    # Posts and a small polarity marker are modeled geometry, not pasted labels.
    for pid,x,r in [('positive_terminal',-100,9),('negative_terminal',100,8)]:
        parts += [cylinder(pid,(x,175,35),r,22),cylinder(pid,(x,165,35),r+3,3)]
        parts.append(box(pid,(x,186.1,35),(3,.2,.6),0))
        if pid=='positive_terminal':
            parts.append(box(pid,(x,186.1,35),(.6,.2,3),0))
    # Internal structure is only needed in the exposed view.
    if cutaway:
        for boundary in [-80,-40,0,40,80]:
            parts.append(box('cell_partitions',(boundary,75,0),(1.5,69,65)))
        for cell in range(6):
            center=-100+40*cell
            for j,z in enumerate(np.linspace(-45,45,7)):
                positive=j%2==0
                pid='positive_plates' if positive else 'negative_plates'
                # A section through the first pack reveals the alternating layers.
                height=118
                if cell==0 and z>0:
                    height=118-(j-3)*16
                parts.append(box(pid,(center,15+height/2,float(z)),(16,height/2,1.9),6 if positive else 7))
                if height==118:
                    parts.append(box(pid,(center+(-9 if positive else 9),138,float(z)),(2.2,5,1.9),1))
                if j<6:
                    sep_h=height-5
                    parts.append(box('separators',(center,15+sep_h/2,float(z)+7.5),(16.5,sep_h/2,.65),8))
            # Same-polarity collection straps; tab geometry is simplified.
            for x in [center-9,center+9]:
                parts.append(box('intercell_connectors',(x,143,0),(2.2,3,48),1))
            if cell<5:
                parts.append(box('intercell_connectors',(center+20,149,0),(11,3,3),1))
        parts += [box('positive_terminal',(-100,151,35),(3,16,3),1),
                  box('negative_terminal',(100,151,35),(3,16,3),1),
                  box('positive_terminal',(-104.5,143,35),(4.5,3,3),1),
                  box('negative_terminal',(104.5,143,35),(4.5,3,3),1)]
    return parts


BATTERY_MODEL = {
        "title_en":"Lead-acid starter battery", "title_ur":"لیڈ ایسڈ بیٹری",
        "variant":"Representative six-cell battery; sectioned plate pack",
        "curriculum_node":"AE/batteries/construction", "build":battery,
        "camera_target":[0,90,0], "distance":780, "elevation":24,
        "hero_azimuth":25,
        "parts":{
            "case":["Container","بیرونی خول"], "lid":["Lid","ڈھکن"],
            "positive_terminal":["Positive terminal","مثبت ٹرمینل"],
            "negative_terminal":["Negative terminal","منفی ٹرمینل"],
            "cell_partitions":["Cell partitions","خانوں کی دیواریں"],
            "positive_plates":["Positive plates","مثبت پلیٹیں"],
            "negative_plates":["Negative plates","منفی پلیٹیں"],
            "separators":["Separators","جدا کرنے والی تہیں"],
            "intercell_connectors":["Straps and intercell links","خانوں کے رابطے"],
        },
        "materials":{6:{"albedo":[.23,.065,.025],"specular":.12},
                     7:{"albedo":[.17,.19,.22],"specular":.2},
                     8:{"albedo":[.72,.70,.59],"specular":.08}},
        "sources":[{
            "url":"https://www.yuasa.com/uk/info-hub/how-a-lead-acid-vehicle-battery-is-constructed",
            "publisher":"GS Yuasa", "document":"How a lead acid vehicle battery is constructed, 2024-09-09",
            "basis":"Six cells, alternating plates, separators, straps, container and lid",
        },{
            "url":"https://www.yuasa.com/uk/info-hub/conventional-automotive-battery-construction",
            "image_url":"https://www.yuasa.com/media/wysiwyg/IH_Automotive_battery_features_cutawau.png",
            "publisher":"GS Yuasa", "basis":"Visually inspected manufacturer exploded cutaway",
            "local_reference":".cache/visual-references/yuasa-battery-cutaway.png",
        }],
        "limitations":[
            "Illustrative geometry and plate count; not a dimensioned model of a particular battery.",
            "Electrolyte and some casing are omitted in the cutaway; the first plate pack is sectioned to expose layers.",
            "Colours distinguish materials for teaching; no capacity, terminal fit or service procedure is specified.",
        ],
    }
