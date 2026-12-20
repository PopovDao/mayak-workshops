from scene import part, title, validate, SPEED, require
def make(target,name,template="sample"):
    d="2d" if target=="godot2d" else "3d"
    require(template in ("sample","blank","measure"),"Unknown preset")
    parts=[]
    def b(key,x,y,z,w,h,l,col="637C8A",angle=0,kind="box",solid=None):
        parts.append(part(kind,key,[x,y,z],[w,h,l],col,angle,solid))
    def mark(k,x,y,z):
        b(k,x,y,z,.76,1.18,.76,"FC931D",0,"mark")
    if d=="2d":
        b("PlayerStart",0,.03,0,.69,1.22,1,"FFE1A1",0,"spawn")
        if template=="sample":
            b("Sill",-1,-1.5,0,11,3,1,"254154")
            b("Pier",6.7,-.72,0,2.87,3,1,"314859")
            b("Dock",11.85,-.15,0,4.8,3,1,"253D52")
            b("Lift",16.7,-1.38,0,2.95,3,1,"2C4858")
            b("Terminal",23.15,-1.5,0,8.4,3,1,"294757")
            b("BeaconBase",-3.82,1.14,0,2.8,.34,1,"6D5848")
            b("Balcony",1.23,2.87,0,3.01,.31,1,"82644E")
            b("Roof",-2,3.86,0,2.46,.36,1,"856850")
            b("Loft",12.3,3.72,0,3.0,.26,1,"846148")
            b("Arch",-5.2,1.02,0,.25,2.05,1,"BD7841",0,"box",False)
            b("Lantern",-5.2,2.26,0,.45,.69,1,"FFE3A0",0,"lamp")
            b("PierLight",14.,2.04,0,.33,.46,1,"FFAB59",0,"lamp")
            for k,x,y in (("First",3.54,.78),("Gap",6.68,1.47),("Arrival",11.8,2.17),("End",24.2,.87)):mark(k,x,y,0)
        else:
            b("Ground",6,-.5,0,36,1,1,"2D546A")
            if template=="measure":
                for i in range(1,6):mark("Distance"+str(i),3*i,.71,0)
    else:
        b("PlayerStart",0,.02,-5,.71,1.64,.71,"2AC4BE",0,"spawn")
        b("Foundation",0,-.39,3,24,.78,28,"615D64")
        if template=="sample":
            for side,t in [(-1,"Left"),(1,"Right")]:
                b(t+"Platform",side*9,.55,3,5.,1.1,28,"996955")
                b(t+"Edge",side*6.7,.14,2,.28,.28,24,"F1BC79")
                for j,z in enumerate([-7,-1,5,11,16]):
                    k=t+str(j)
                    b(k+"Pillar",side*7.7,3.26,z,1.13,4.4,1.13,"D29563",0,"pillar")
                    b(k+"Top",side*7.7,5.5,z,1.57,.43,1.57,"4B5A5D")
                    b(k+"Rim",side*7.7,5.23,z,1.41,.14,1.41,"F2C682")
                    if j in (0,2,4):
                        b(k+"Light",side*7.7,6.09,z,.77,.77,.77,"FFCE6C",0,"lamp")
                b(t+"Beam",side*7.7,5.97,4.5,.89,.48,24,"5D6460")
                b(t+"Post",side*2.75,2.47,5.6,1.12,4.94,1.43,"B86042")
                b(t+"Crown",side*2.75,4.67,5.6,1.9,.49,1.92,"E9B269")
                b(t+"Stand",side*2.75,.67,5.6,1.8,1.34,2.12,"516166")
                b(t+"Sconce",side*2.75,2.23,4.67,.5,.94,.5,"FFBE62",0,"lamp")
                b(t+"Bollard",side*3.9,.54,-3.5,.92,1.08,.92,"315254",0,"pillar")
                b(t+"Bowl",side*3.9,1.27,-3.5,.75,.47,.75,"F5AD56",0,"lamp")
                b(t+"Box",side*4.46,.57,1,1.81,1.14,2.64,"416568",side*23)
                b(t+"Cap",side*4.46,1.18,1,1.91,.09,2.74,"E0A463",side*23)
                b(t+"Gate",side*4.29,2.31,14.3,2.26,4.62,2.52,"A85F48")
                b(t+"Line",side*1.72,.007,1,.105,.018,22,"F3CB89",0,"box",False)
            b("Lintel",0,5.32,5.6,7.8,.84,1.52,"3C585C")
            b("Entablature",0,5.81,5.6,8.15,.23,1.76,"ECAE61")
            b("Keystone",0,4.72,5.6,.85,.76,.94,"FBC778",0,"lamp")
            b("Plinth",0,.42,13.,3.8,.84,3.7,"456366",0,"pillar")
            b("Column",0,1.96,13.,1.62,2.4,1.62,"D59358",0,"pillar")
            b("Signal",0,3.66,13.,1.42,1.42,1.42,"79FFEA",0,"lamp")
            mark("Near",-.55,1,-.8);mark("Crossing",.61,1,5.6);mark("Far",-.52,1,10.17)
        elif template=="measure":
            for j in range(1,6):
                mark("Distance"+str(j),0,1,j*3-5)
                b("MarkLine"+str(j),0,.007,j*3-5,12,.02,.12,"F7D581",0,"box",False)
    doc={"version":1,"scenery":template=="sample","dimension":d,"title":title(name),"theme":"dusk" if d=="2d" else "dawn","movement":dict(SPEED),"items":parts}
    return validate(doc,target)
