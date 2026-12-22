"""Step-by-step visual aids drawn in the lower part of the approved panel."""
from math import sin, cos, pi

GOLD='#ffdb36'
BLUE='#48dce2'
MUTED='#38638d'
NAVY='#062552'

def animate(d,r,step,count,fit):
    p=r['params']; k=p['topic']; i=p['index']
    a,b=i%12+2,i//12+2
    d.rounded_rectangle((111,976,610,1116),16,fill=NAVY)
    progress=min(1,max(.25,(5-count)/4))
    if k=='area':
        size=round(94*b/(a+14))
        d.rectangle((205,998,299,1092),fill=BLUE)
        if step:
            d.rectangle((205,998,205+size,998+size),fill=GOLD if step==1 else NAVY)
        fit(d,(432,1020),['Cuadrado inicial','Área retirada','Área restante'][step],24,245)
        fit(d,(432,1056),[f'Lado {a+14}',f'Lado {b}',r['next']+' u²'][step],25,235,GOLD)
    elif k in ('rectangulos','caminos','tablero'):
        if k=='rectangulos':nx,ny=b+12,a
        elif k=='caminos':nx,ny=i%6+2,i//6%6+5
        else:nx,ny=2*(b+13),2*a
        cell=min(34,420/nx,116/ny);left=360-cell*nx/2;top=1046-cell*ny/2
        for y in range(ny):
            for x in range(nx):
                u=left+x*cell;v=top+y*cell
                if k=='tablero':
                    if y==0 and x%2==0 and x<2*a:continue
                    d.rectangle((u,v,u+cell,v+cell),fill=BLUE if (x+y)%2==0 else MUTED)
                else:
                    d.rectangle((u,v,u+cell,v+cell),outline=MUTED)
        if k=='rectangulos':
            for y in [0,ny-1]:
                d.line((left,top+y*cell,left+nx*cell*progress,top+y*cell),BLUE,3)
            if step:
                for x in [1,nx-1]:
                    d.line((left+x*cell,top,left+x*cell,top+ny*cell),GOLD,3)
            if step==2:d.rectangle((left+cell,top,left+(nx-1)*cell,top+(ny-1)*cell),outline=GOLD,width=4)
        elif k=='caminos':
            x=left+cell;y=top+(ny-i//36-1)*cell
            d.ellipse((x-4,y-4,x+4,y+4),fill='#ff668a')
            if step==1:d.line([(left,top+ny*cell),(left,y),(x,y),(x,top),(left+nx*cell,top)],GOLD,2)
            if step==2:d.line([(left,top+ny*cell),(left+nx*cell,top+ny*cell),(left+nx*cell,top)],BLUE,3)
        else:
            if step>=1:
                for x in range(nx):
                    if x%2 or x>=2*a:d.rectangle((left+x*cell,top,left+(x+1)*cell,top+2*cell),outline=GOLD)
            if step==2:
                for y in range(2,ny):
                    for x in range(0,nx,2):
                        d.rectangle((left+x*cell,top+y*cell,left+(x+2)*cell,top+(y+1)*cell),outline=GOLD)
    elif k=='cubos':
        for y in [1080,1002]:
            pts=[(216,y),(292,y),(329,y-18),(253,y-18)]
            d.line(pts+[pts[0]],GOLD if step!=1 else MUTED,3)
            for x,z in pts:
                if y==1080:d.line((x,z,x,z-78),BLUE if step else MUTED,3)
                d.ellipse((x-4,z-4,x+4,z+4),fill=NAVY,outline='white')
        fit(d,(458,1020),['8 horizontales','4 verticales','Sin esquinas'][step],24,220)
        fit(d,(458,1060),[f'8 × {a-2}',f'4 × {b+11}',r['next']][step],26,200,GOLD)
    elif k=='reloj':
        d.ellipse((210,988,324,1102),outline=BLUE,width=3)
        for j in range(12):
            t=j*pi/6
            d.ellipse((265+50*sin(t),1043-50*cos(t),269+50*sin(t),1047-50*cos(t)),fill='white')
        for degrees,length,color in [(24*b,47,BLUE),(30*(a-1)+2*b,32,GOLD)][:min(2,step+1)]:
            rad=degrees*pi/180
            d.line((267,1045,267+length*sin(rad),1045-length*cos(rad)),color,4)
        fit(d,(452,1032),['Minutero','Horario','Arco menor'][step],28,218,GOLD)
    elif k=='condicional':
        from math import comb
        groups=[comb(a,2),a*b,comb(b,2)]
        for j,(label,total) in enumerate(zip(['RR','RA','AA'],groups)):
            x=200+j*160
            fill=MUTED if step and j==2 else GOLD if step==2 and j==0 else BLUE
            for m,letter in enumerate(label):
                u=x-17+34*m
                d.ellipse((u-14,993,u+14,1021),fill='#ff6580' if letter=='R' else '#28acf0')
                fit(d,(u,999),letter,16,24,NAVY)
            fit(d,(x,1035),str(total),24,110,fill)
            if step and j==2:d.line((x-36,1059,x+36,1030),GOLD,3)
        fit(d,(360,1070),['Todos los pares','Sin dos azules','Dos rojas entre los pares restantes'][step],21,445)
    elif k=='juego':
        m=a+1;take=1+(b-2)%m
        group=m+1;start=360-14*group
        for j in range(group):
            u=start+j*28
            d.ellipse((u,1020,u+22,1042),fill=GOLD if step==2 and j<take else BLUE)
        fit(d,(360,1060),[f'Un bloque de {group}',f'Retira {take} antes de los bloques',
            f'Ejemplo: si quitan {take}, quita {group-take}'][step],23,450)
    elif k=='encuentro':
        v=2*a+20;fraction=v/(v+30)
        move=(step+progress)/3
        d.line((158,1041,562,1041),MUTED,4)
        for x,color in [(158+404*fraction*move,BLUE),(562-404*(1-fraction)*move,GOLD)]:
            d.ellipse((x-9,1032,x+9,1050),fill=color)
        fit(d,(360,997),f'{v} km/h       +       30 km/h',22,400)
        fit(d,(360,1069),f'Distancia inicial: {(v+30)*b} km',21,450)
    else:
        # Show the intermediate results of this particular solution in sequence.
        for j,item in enumerate(r['procedure_steps']):
            left=133+154*j
            if j:d.line((left-16,1040,left,1040),BLUE if j<=step else MUTED,3)
            d.rounded_rectangle((left,1001,left+138,1080),10,fill='#12335b',
                                outline=GOLD if j==step else MUTED,width=2)
            fit(d,(left+69,1011),f'PASO {j+1}',17,124,BLUE if j<=step else 'white')
            result=item['calculation'].split(' = ')[-1]
            if j==2:result=r['next']
            if len(result)>12:result=item['calculation'].split(' = ')[0].split(':')[0]
            fit(d,(left+69,1040),result if j<=step else '?',25,130,GOLD if j<=step else MUTED)
    d.rectangle((144,1108,576,1110),fill=MUTED)
    d.rectangle((144,1108,144+int(144*(step+progress)),1110),fill=GOLD)
