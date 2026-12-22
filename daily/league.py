"""Reto Visual 70: retos por conocimiento. No usa servicios externos."""
from datetime import date
from fractions import Fraction as F
from math import comb, gcd, ceil
from random import Random
from textwrap import wrap

START='2026-12-23'
LEVELS=('BÁSICO','INTERMEDIO','AVANZADO','EXPERTO','MAESTRO','ÉLITE')
SECONDS=(13,15,17,20,23,26)
# Una o dos mecánicas por posición. La corrección usa otra temática.
WEEK=(
 ('Lógica en tres pasos','¿Qué dato te falta?',(1,2,3),('serie','edades','deduccion')),
 ('Álgebra sin calculadora','¿Puedes evitar el despeje?',(2,3,4),('simbolos','sistema','letras funcion')),
 ('Geometría oculta','¿Qué parte no se ve?',(2,3,5),('area','rectangulos','cubos fractal')),
 ('¿Azar o estrategia?','¿Cambias tu apuesta?',(2,4,5),('parejas','condicional','caminos paradoja')),
 ('Contra el reloj','¿Qué opción ahorra más?',(3,4,5),('encuentro deposito','reloj','optimo')),
 ('Reto de olimpiada','¿Puedes probarlo?',(3,5,6),('multiplos','casillas','tablero')),
 ('Desafío extremo','¿Hay una jugada ganadora?',(4,5,6),('red','mentiras','juego restricciones')),
)
KINDS=tuple(k for *_,slots in WEEK for slot in slots for k in slot.split())
COUNT=144

def duration(levels):
    return 10+sum(17+SECONDS[i-1] for i in levels)

def problem(k,i):
    """Each worked result is also checked against an independent calculation."""
    if type(i) is not int or not 0<=i<COUNT: raise ValueError('Índice fuera del banco')
    a,b=i%12+2,i//12+2
    def pack(question,answer,check,*steps):
        if answer!=check: raise ValueError((k,i,answer,check))
        return question,F(answer),steps
    if k=='serie':
        s=a+b; t=s+b+1
        return pack(f'{a}, {s}, {t}, ¿? Cada salto crece en uno. ¿Qué número sigue?',t+b+2,a+3*(b+1),
          ('Mide el primer salto.',f'{s} - {a} = {b}'),('El siguiente crece en uno.',f'{t} - {s} = {b+1}'),('Suma el nuevo salto.',f'{t} + {b+2} = {t+b+2}'))
    if k=='edades':
        n=a+7;total=2*n+b
        return pack(f'Ana y Leo suman {total} años. Ana tiene {b} más. ¿Qué edad tiene Leo?',(total-b)//2,n,
          ('Quita la ventaja de Ana.',f'{total} - {b} = {2*n}'),('Quedan dos edades iguales.',f'{2*n} / 2 = {n}'),('Verifica la suma con Ana.',f'{n} + {n+b} = {total}'))
    if k=='deduccion':
        n=a+b;legs=2*a+4*b
        return pack(f'Hay {n} aves y conejos en total. Cuento {legs} patas. ¿Cuántos conejos hay?',(legs-2*n)//2,b,
          ('Si todos fueran aves, tendrían dos patas.',f'2 × {n} = {2*n}'),('Encuentra las patas extra.',f'{legs} - {2*n} = {2*b}'),('Cada conejo añade dos patas.',f'{2*b} / 2 = {b}'))
    if k=='simbolos':
        return pack(f'P + P = {2*a}. P × Q = {a*b}. ¿Cuánto vale Q + P?',a+b,a*b//a+a,
          ('Dos piezas iguales forman el total.',f'P = {2*a} / 2 = {a}'),('Divide el producto entre P.',f'Q = {a*b} / {a} = {b}'),('Suma las piezas.',f'{a} + {b} = {a+b}'))
    if k=='sistema':
        c=b+14;s=a+c;p=a*c
        return pack(f'x + y = {s} y xy = {p}. Sin despejar, ¿cuánto vale x² + y²?',s*s-2*p,a*a+c*c,
          ('Eleva la suma al cuadrado.',f'{s}² = {s*s}'),('El producto aparece dos veces.',f'2xy = 2 × {p} = {2*p}'),('Resta el término cruzado.',f'{s*s} - {2*p} = {a*a+c*c}'))
    if k=='letras':
        # Choose distinct nonzero digits and a multiplier. AB and BA are decimal.
        x=i%8+1;y=(x+i//8%8)%9+1;m=i//64+2
        t=m*(10*x+y)+10*y+x
        return pack(f'AB y BA son números de dos cifras. A = {x} y {m} × AB + BA = {t}. ¿Qué dígito es B?',(t-(10*m+1)*x)//(10+m),y,
          ('Escribe las decenas y las unidades.',f'AB = {10*x} + B, BA = 10B + {x}'),('Agrupa las copias de B.',f'{m+10}B = {t} - {(10*m+1)*x}'),('Divide para obtener el dígito.',f'B = {(m+10)*y} / {m+10} = {y}'))
    if k=='funcion':
        c=a*a+b*a
        return pack(f'f(x) = x² + {b}x. Si f({a} + h) = f({a}) y h no es cero, ¿cuánto vale h?',-2*a-b,next(h for h in range(-40,0) if (a+h)**2+b*(a+h)==c),
          ('Expande la diferencia.',f'h² + {2*a+b}h = 0'),('Extrae el factor común.',f'h(h + {2*a+b}) = 0'),('Descarta la raíz cero.',f'h = {-2*a-b}'))
    if k=='area':
        n=a+14
        return pack(f'De un cuadrado de lado {n} recortas otro de lado {b}. ¿Qué área queda?',n*n-b*b,(n-b)*(n+b),
          ('Calcula el área exterior.',f'{n}² = {n*n}'),('Calcula el recorte.',f'{b}² = {b*b}'),('Resta el área retirada.',f'{n*n} - {b*b} = {n*n-b*b}'))
    if k=='rectangulos':
        c=b+12;v=comb(a+1,2);w=comb(c+1,2)
        return pack(f'En una cuadrícula de {a} por {c} celdas, ¿cuántos rectángulos hay sobre las líneas? Incluye cuadrados.',v*w,sum(range(a+1))*sum(range(c+1)),
          ('Elige dos líneas horizontales.',f'{a+1} × {a} / 2 = {v}'),('Elige dos verticales.',f'{c+1} × {c} / 2 = {w}'),('Cada par de pares da un rectángulo.',f'{v} × {w} = {v*w}'))
    if k=='cubos':
        n=b+13;ans=4*(2*(a-2)+n-2)
        return pack(f'Pintas un bloque de {a} × {a} × {n} cubitos por fuera. ¿Cuántos tienen justo dos caras pintadas?',ans,8*a+4*n-24,
          ('Usa las ocho aristas de las bases sin esquinas.',f'8 × ({a} - 2) = {8*(a-2)}'),('Añade las cuatro aristas verticales sin extremos.',f'4 × ({n} - 2) = {4*(n-2)}'),('Suma ambos grupos.',f'{8*(a-2)} + {4*(n-2)} = {ans}'))
    if k=='fractal':
        n=i%4+2;x=i//4+3
        return pack(f'Hay {x} triángulos. Cada uno se divide en 4 y pierde el central. Repite {n} veces. ¿Cuántos quedan?',x*3**n,sum(x*comb(n,j)*2**j for j in range(n+1)),
          ('Cuenta los hijos conservados.', '4 - 1 = 3'),('Repite el factor en cada etapa.',f'3^{n} = {3**n}'),('Incluye todos los originales.',f'{x} × {3**n} = {x*3**n}'))
    if k=='parejas':
        c=b+12
        return pack(f'Con {a} gorras y {c} camisetas distintas, ¿cuántos conjuntos de una gorra y una camiseta hay?',a*c,sum(c for _ in range(a)),
          ('Elige primero la gorra.',f'{a} opciones'),('Cada gorra admite todas las camisetas.',f'{c} por gorra'),('Aplica la regla del producto.',f'{a} × {c} = {a*c}'))
    if k=='condicional':
        t=comb(a+b,2)-comb(b,2);g=comb(a,2)
        return pack(f'Hay {a} rojas y {b} azules. Sacas dos al azar sin reposición. Si salió alguna roja, ¿probabilidad de dos rojas?',F(g,t),F(a-1,a-1+2*b),
          ('Cuenta todos los pares posibles.',f'C({a+b},2) = {comb(a+b,2)}'),('Excluye los pares azules.',f'{comb(a+b,2)} - {comb(b,2)} = {t}'),('Divide los pares rojos entre los admitidos.',f'{g}/{t} = {F(g,t)}'))
    if k=='caminos':
        x=i%6+2;y=i//6%6+5;u=i//36+1
        # Always put the forbidden point strictly before the end.
        n=comb(x+y,x);bad=(u+1)*comb(x+y-u-1,x-1)
        row=[1]*(x+1)
        for j in range(1,y+1):
            for z in range(1,x+1):row[z]=0 if (z,j)==(1,u) else row[z]+row[z-1]
        return pack(f'De (0,0) a ({x},{y}) solo avanzas uno arriba o a la derecha. ¿Cuántas rutas evitan (1,{u})?',n-bad,row[x],
          ('Elige las posiciones de los pasos a la derecha.',f'C({x+y},{x}) = {n}'),('Multiplica los caminos antes y después del punto.',f'{u+1} × C({x+y-u-1},{x-1}) = {bad}'),('Descuenta las rutas prohibidas.',f'{n} - {bad} = {n-bad}'))
    if k=='paradoja':
        c=b+13
        return pack(f'Ida a {a} km/h y vuelta por la misma ruta a {c} km/h, sin pausas. ¿Velocidad media en km/h?',F(2*a*c,a+c),2/(F(1,a)+F(1,c)),
          ('Elige una distancia divisible entre ambas velocidades.',f'{a} × {c} = {a*c} km por tramo'),('Suma los tiempos de ambos tramos.',f'{c} + {a} = {a+c} h'),('Divide distancia total entre tiempo total.',f'{2*a*c}/{a+c} = {F(2*a*c,a+c)}'))
    if k=='encuentro':
        v=2*a+20;d=(v+30)*b
        return pack(f'Dos ciclistas separados {d} km salen al encuentro a {v} y 30 km/h. ¿En cuántas horas se cruzan?',d//(v+30),b,
          ('Suma las velocidades de acercamiento.',f'{v} + 30 = {v+30} km/h'),('Divide la separación entre esa velocidad.',f'{d} / {v+30} = {b} h'),('Verifica las distancias.',f'{v*b} + {30*b} = {d} km'))
    if k=='deposito':
        cap=a*b*3
        return pack(f'Entran {a+b} litros por minuto y salen {b}. El tanque vacío admite {cap} litros. ¿Minutos hasta llenarse?',cap//a,3*b,
          ('Resta la fuga del caudal de entrada.',f'{a+b} - {b} = {a} L/min'),('Divide la capacidad entre el caudal neto.',f'{cap} / {a} = {3*b} min'),('Comprueba el volumen.',f'{3*b} × {a} = {cap} L'))
    if k=='reloj':
        h=a-1;m=4*b;d=abs(30*h-5.5*m);ans=int(min(d,360-d))
        return pack(f'A las {h}:{m:02d}, ¿cuántos grados mide el ángulo menor entre las dos manecillas?',ans,min((30*h+m//2-6*m)%360,(6*m-30*h-m//2)%360),
          ('El minutero avanza seis grados por minuto.',f'6 × {m} = {6*m}°'),('La aguja corta también avanza.',f'30 × {h} + {m}/2 = {30*h+m//2}°'),('Elige el arco menor.',f'mín({int(d)}, {360-int(d)}) = {ans}°'))
    if k=='optimo':
        n=4*(a+12*(b-2)+5)+2;lo=1
        x=n//4;ans=x*(n-2*x)
        return pack(f'Un muro cubre un lado. Cercas los otros tres con {n} m. Ancho entero positivo en m. ¿Área máxima?',ans,max(w*(n-2*w) for w in range(lo,n//2)),
          ('Resta dos anchos para hallar el largo.',f'A = x({n} - 2x)'),('El vértice está a mitad de las raíces.',f'x = {n}/4 = {x} + 1/2'),('Los enteros vecinos dan el mismo máximo.',f'{x} × {n-2*x} = {ans} m²'))
    if k=='multiplos':
        n=10*b+101;d=a+2;v=d*3//gcd(d,3);total=n//d+n//3-n//v
        return pack(f'Del 1 al {n}, ¿cuántos enteros son múltiplos de {d} o de 3, contando cada uno una vez?',total,sum(j%d==0 or j%3==0 for j in range(1,n+1)),
          ('Cuenta los múltiplos de cada divisor.',f'{n//d} + {n//3} = {n//d+n//3}'),('Los comunes se cuentan dos veces.',f'mcm({d},3) = {v}: hay {n//v}'),('Resta una copia de los comunes.',f'{n//d+n//3} - {n//v} = {total}'))
    if k=='casillas':
        n=a*(b-1)+1
        return pack(f'Hay {a} colores con fichas ilimitadas. Sin mirar, ¿cuántas debes sacar para asegurar {b} del mismo color?',n,next(j for j in range(1,200) if ceil(j/a)>=b),
          ('Imagina el peor caso por color.',f'{b} - 1 = {b-1}'),('Llena todos los grupos hasta ese límite.',f'{a} × {b-1} = {n-1}'),('Una ficha más fuerza la coincidencia.',f'{n-1} + 1 = {n}'))
    if k=='tablero':
        # Remove first k black squares of the first row. Pair all lower rows
        # horizontally except row two, which pairs vertically with surviving cells.
        n=2*a;w=2*(b+13);lost=a
        ans=n*w//2-lost
        return pack(f'Tablero {n} × {w} alternado. Quitas {lost} negras de la fila superior. ¿Máximo de dominós 1 × 2 sin traslape?',ans,w-lost+(n-2)*w//2,
          ('Cada dominó exige una negra y una blanca.',f'Negras restantes: {n*w//2} - {lost}'),('Cubre la fila superior con fichas verticales.',f'{w} - {lost} = {w-lost} fichas'),('Desde la tercera fila usa horizontales. Alcanzas el límite.',f'{w-lost} + {(n-2)*w//2} = {ans}'))
    if k=='red':
        c=b+14;edges=a*c
        return pack(f'Cada uno de {a} nodos A se une a los {c} nodos B. Sin más enlaces. ¿Ciclos de 4 sin orientación ni inicio fijo?',comb(a,2)*comb(c,2),edges*(a-1)*(c-1)//4,
          ('Elige dos vértices del grupo A.',f'C({a},2) = {comb(a,2)}'),('Elige dos vértices del grupo B.',f'C({c},2) = {comb(c,2)}'),('Cada selección define un único ciclo sin orientación.',f'{comb(a,2)} × {comb(c,2)} = {comb(a,2)*comb(c,2)}'))
    if k=='mentiras':
        n=a+b
        possible=[j for j in range(n+1) if j==a*(j!=b)+b*(j!=n)]
        if possible!=[b]:raise ValueError('Deducción ambigua')
        return pack(f'De {n} personas, {a} dicen «hay {b} mentirosos» y el resto dice «todos mienten». ¿Cuántos mienten?',b,possible[0],
          ('Si todos mintieran, el segundo grupo diría la verdad.',f'Mentirosos < {n}'),('Quienes dicen «todos» mienten.',f'{n} - {a} = {b}'),('El primer grupo acierta y la cuenta se cumple.',f'{a} veraces y {b} mentirosos'))
    if k=='juego':
        m=a+1;t=(b+1)*(m+1)+1+(b-2)%m;ans=t%(m+1)
        losing=[True]
        for j in range(1,t+1):losing.append(not any(losing[max(0,j-m):j]))
        return pack(f'Hay {t} fichas. Por turno quitas de 1 a {m}. Gana quien toma la última. ¿Cuántas quitas para forzar victoria?',ans,next(j for j in range(1,m+1) if losing[t-j]),
          ('Deja un múltiplo que puedas mantener.',f'Bloque = {m} + 1 = {m+1}'),('Retira el residuo inicial.',f'{t} = {b+1} × {m+1} + {ans}'),('Si retiran x, completa otro bloque hasta llegar a cero.',f'Respuesta: {m+1} - x'))
    if k=='restricciones':
        n=a+b+2;limit=b+1
        # x,y,z positive and x<=limit
        ans=comb(n-1,2)-comb(n-limit-1,2)
        return pack(f'x + y + z = {n}. Son enteros positivos y x no supera {limit}. ¿Cuántas ternas ordenadas hay?',ans,sum(n-x-1 for x in range(1,limit+1)),
          ('Elige dos cortes entre unidades consecutivas.',f'C({n-1},2) = {comb(n-1,2)}'),('Para excluir x mayor al límite, réstale el límite.',f'C({n-limit-1},2) = {comb(n-limit-1,2)}'),('Resta las ternas descartadas.',f'{comb(n-1,2)} - {comb(n-limit-1,2)} = {ans}'))
    raise ValueError(k)

def make(k,i,level):
    if not any(k in slot.split() and level==grade for *_,grades,slots in WEEK
               for grade,slot in zip(grades,slots)):
        raise ValueError('Nivel incorrecto para la mecánica')
    q,result,steps=problem(k,i)
    rng=Random(f'{k}:{i}')
    answer=str(result)
    if k=='condicional':
        a,b=i%12+2,i//12+2
        candidates=[F(a,a+b),F(a-1,a+b-1),F(a-1,a+b),1-result,F(1,2),F(1,3)]
    elif k=='cubos':
        a,b=i%12+2,i//12+2
        candidates=[result+8,result-4,8*(a-2),4*(b+11),result+4]
    elif k=='area':
        a,b=i%12+16,i//12+2
        candidates=[(a-b)**2,a*a-b,a*a+b*b]
    elif k=='rectangulos':
        a,c=i%12+2,i//12+14
        candidates=[a*c,comb(a,2)*comb(c,2),result-a*c,result+1]
    elif k=='juego':
        candidates=list(range(1,i%12+4))
    else:
        delta=max(1,abs(int(result))//10)
        candidates=[result+t for t in [-delta,delta,-1,1,-2,2] if result<0 or result+t>0]
    wrong=list(dict.fromkeys(str(x) for x in candidates if x!=result))
    choices=[answer]+rng.sample(wrong,2)
    rng.shuffle(choices)

    lines=wrap(q,32,break_long_words=False)
    return dict(kind='league',catalog_id=f'liga-{k}-{i:03d}',params=dict(topic=k,index=i),
                difficulty=LEVELS[level-1],level=level,question_lines=lines,choices=choices,
                correct=choices.index(answer),next=answer,explanation=steps[-1][0],
                solution_lines=[steps[-1][1]],spoken_answer=answer.replace('/',' entre ').replace('-','menos '))

def solution(p):
    return problem(p['topic'],p['index'])[1]

def select(history,rejected,day):
    idx=date.fromisoformat(day).weekday()
    ordered=sorted(history,key=lambda r:(r.get('episode',0),r.get('revision',1)))
    used={r.get('catalog_id') for h in history for r in h.get('rounds',[])}
    previous=[r.get('params',{}).get('topic') for h in ordered[-(2 if rejected else 6):] for r in h.get('rounds',[])]
    recent={h.get('family') for h in ordered[-2:]}|{rejected}
    for shift in range(7):
        d=(idx+shift)%7
        topic=f'liga_{d}'
        if 'catalog_'+topic in recent:continue
        title,hook,levels,slots=WEEK[d]
        rounds=[]
        for level,slot in zip(levels,slots):
            # A full cycle modulo 144, offset by topic, avoids adjacent numbers.
            for j in range(COUNT):
                for k in slot.split():
                    i=(j*53+KINDS.index(k)*19+41)%COUNT
                    if k not in previous and f'liga-{k}-{i:03d}' not in used:
                        rounds.append(make(k,i,level))
                        break
                else:continue
                break
            else:break
        if len(rounds)!=3:continue
        return dict(topic=topic,pack_id='-'.join(r['catalog_id'] for r in rounds),
                    title=title,hook=hook,rounds=rounds)
    raise ValueError('Catálogo agotado o sin tema distinto')
