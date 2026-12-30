// Create a Horse - 3D view and painting engine (WebGL 2, no libraries)
// A "doc" is one texture being painted: the original picture + paint layers. The original itself is never changed.
import {unfold} from './unfold.js';
import {join} from './mix.js';
const NOISE = `
float h3(vec3 p){ p = fract(p * .3183099 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float n3(vec3 x){ vec3 i = floor(x), f = fract(x); f = f*f*(3.-2.*f);
  return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z); }
float fbm(vec3 p){ return .5*n3(p)+.25*n3(p*2.1)+.15*n3(p*4.3)+.1*n3(p*8.7); }
float cell(vec3 x, out float id){ vec3 p=floor(x),f=fract(x); float a=9.; id=0.; for(int k=-1;k<=1;k++)for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){ vec3 g=vec3(i,j,k),o=vec3(h3(p+g),h3(p+g+7.3),h3(p+g+13.7)); float d=length(g+o-f); if(d<a){a=d;id=h3(p+g+3.);} } return a; }
float grain(vec3 p,int t,float e){ float id;
  if(t==1){ float a=n3(vec3(p.x*150.,p.y*150.,p.z*17.)/e),b=n3(vec3(p.x*85.,p.y*20.,p.z*85.)/e); return smoothstep(.36,.78,a*.55+b*.45); }
  if(t==2){ float v=cell(p*55./e,id); return smoothstep(.34,.18,v)*step(.3,id); }
  if(t==3){ float v=cell(p*13./e+fbm(p*9./e)*.5,id); return smoothstep(.6,.2,v)*.95; }
  if(t==4){ return smoothstep(.43,.55,fbm(p*9./e+fbm(p*5./e)*2.)); }
  return 1.; }`;
const QUAD = `#version 300 es
void main(){ vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2); gl_Position=vec4(p*2.-1.,0,1); }`;
const H = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D; precision highp usampler2D;
`;
const MESHV = `#version 300 es
layout(location=0) in vec3 pos; layout(location=1) in vec3 nor; layout(location=2) in vec2 uv; layout(location=3) in vec2 uv0; uniform mat4 vp; out vec3 P,N; out vec2 T,T0;
void main(){ P=pos; N=nor; T=uv; T0=uv0; gl_Position=vp*vec4(pos,1); }`;
const UVV = `#version 300 es
layout(location=0) in vec3 pos; layout(location=1) in vec3 nor; layout(location=2) in vec2 uv; out vec3 P,N; out vec2 T;
void main(){ P=pos; N=nor; T=uv; gl_Position=vec4(uv*2.-1.,0,1); }`;
// flat picture tools: X = the pixel. TWINV: the same tools for the other side of the horse, there X = the pixel that lies opposite
const FLATV = `#version 300 es
uniform vec2 dim; out vec2 X; void main(){ vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2); X=p*dim; gl_Position=vec4(p*2.-1.,0,1); }`;
const TWINV = `#version 300 es
layout(location=0) in vec2 uv; layout(location=1) in vec2 mu; uniform vec2 dim; out vec2 X; void main(){ X=mu*dim; gl_Position=vec4(uv*2.-1.,0,1); }`;
const PROG = {
  // what you see
  show: [MESHV, H + `in vec3 P,N; in vec2 T,T0; uniform sampler2D map; uniform vec3 eye; uniform float cut,flatL,gt; uniform int fk; uniform vec4 mD,mA,mS,mE; uniform vec3 gc; uniform sampler2D fxm,fa; uniform float fxOwn,faOn,faShow,fxcOn; uniform vec3 fxc; uniform vec4 ring; uniform float sym,mkOn,mkT,tipOn,slOn; uniform sampler2D mk,tip,sl; uniform vec3 rr,ru,tc; out vec4 o;
   float mq(vec2 t){ float q=texture(mk,t).r; return mkOn<0.?1.-q:q; } float sq(vec2 t){ return (mkOn!=0.?mq(t):1.)*(slOn>0.?texture(sl,t).r:1.); }
   vec3 line(vec3 k,vec2 a,vec2 b){ if(slOn<=0.&&mkOn==0.)return k; float lo=1.,hi=0.,lo2=1.,hi2=0.; for(int i=0;i<12;i++){ float g=float(i)*.5235988; vec2 d=a*cos(g)+b*sin(g); float q=sq(T+d*2.),r=sq(T+d*3.2); lo=min(lo,q); hi=max(hi,q); lo2=min(lo2,r); hi2=max(hi2,r); } if(hi>=.12&&lo<.12)return mod(gl_FragCoord.x+gl_FragCoord.y,16.)<8.?vec3(1.):vec3(.84,.1,.42); return hi2>=.12&&lo2<.12?mix(k,vec3(.1,.08,.22),.75):k; }
   float tp(vec3 x,vec3 m,float s){ vec3 d=x-ring.xyz; vec2 t=vec2(dot(d,rr)*s,-dot(d,ru))/ring.w*.5+.5; vec3 f=cross(ru,rr); return any(greaterThan(abs(t-.5),vec2(.5)))?0.:textureLod(tip,t,1.).r*smoothstep(1.,.7,abs(dot(d,f))/ring.w)*smoothstep(-.1,.2,dot(m,f)); }
   void main(){ vec2 tx=dFdx(T),ty=dFdy(T); vec4 c=texture(map,T); float a=1.; if(cut>1.5){ o=vec4(c.rgb,max(c.r,max(c.g,c.b)))*.9; return; } if(cut>.5){ c.a=min(c.a,textureLod(map,T,0.).a); if(cut>1.1){ vec2 q=1.5/vec2(textureSize(map,0)); c.a=max(c.a,max(max(textureLod(map,T+vec2(q.x,0),0.).a,textureLod(map,T-vec2(q.x,0),0.).a),max(textureLod(map,T+vec2(0,q.y),0.).a,textureLod(map,T-vec2(0,q.y),0.).a))); } a=clamp((c.a-.42)/max(fwidth(c.a),.0001)+.5,0.,1.); if(a<=.02)discard; }
     vec3 n=normalize(N),v=normalize(eye-P); if(dot(n,v)<0.)n=-n; vec3 L=normalize(vec3(-.45,.95,-.25)),F=normalize(v+vec3(0,.35,0));
     float s=.5+.5*dot(n,L); s=s*s; float f=max(dot(n,F),0.); vec3 l=vec3(.50,.47,.47)+vec3(.50,.48,.43)*s+vec3(.20,.19,.18)*f; l*=mix(.86,1.,clamp(n.y*.5+.6,0.,1.));
     vec3 C=mix(l,vec3(1),flatL); if(fk==3)C=clamp(C+gc,0.,1.); vec3 k=c.rgb*C,k0=c.rgb*mix(l,vec3(1),flatL); float tm=gt/60.;
     if(fk==1){ vec4 q=texture(fxm,T0); float st=q.r,sm=q.g*2.,fr=1.-dot(v,n),oo=(1./(st+1e-7))*(sm*1.5+.5); vec3 rf=reflect(v,n); float sr=smoothstep(-oo,oo,sin(rf.y*5.))*2.-1.; fr=smoothstep(-oo,oo,sin(fr*16.*(1.-sm*.3)))*2.-1.; float mx=(fr*.5+.5*sr)*.5+.5; k*=mix(vec3(1),mix(vec3(1.3),k,st*mx),st); }   // shine (GLShinyHorseShader)
     else if(fk==2){ float fr=1.-dot(v,n),r1=fr+.3*(sin(length(P.xz)*2.+fr*mA.r*14.+.333*(k.r+k.g+k.b)*mA.g*32.2))*.5+.5; k=mix(k,k*clamp(r1,0.,1.3),mA.a); }   // metallic (GLMetallicHorseShader)
     else if(fk==3){ float t=tm*.14; float sp=sin(smoothstep(.4,1.,mod(texture(fxm,T0*7.+vec2(t*180.)).b+texture(fxm,T0*4.).b+t*300.,1.))*3.14159265);   // galaxy (GLGalaxyHorseShader)
       float an=t*40.+P.z,s=sin(an),co=cos(an),oc=1.-co; vec3 ax=vec3(.57735); mat3 M=mat3(oc*ax.x*ax.x+co,oc*ax.x*ax.y-ax.z*s,oc*ax.z*ax.x+ax.y*s, oc*ax.x*ax.y+ax.z*s,oc*ax.y*ax.y+co,oc*ax.y*ax.z-ax.x*s, oc*ax.z*ax.x-ax.y*s,oc*ax.y*ax.z+ax.x*s,oc*ax.z*ax.z+co); vec3 rv=v*M;
       vec2 pu=T0*mA.r+vec2(t*2.); float fr=dot(v,n),g=0.; for(float i=1.25;i>.25;i-=.25){ pu*=1.18; pu+=vec2(t*2.); g+=i*texture(fxm,pu+rv.xy*(.05+.1*(1.-fr))*i).r; }
       g=min(g,.29)+(max(g,.29)-.29)*sp; g*=clamp(2.*fr-.4,0.,1.)*c.a; k=k+.7*(g*2.*gc+smoothstep(0.,1.,vec3(g))); }
     else if(fk==6){ vec4 e=texture(fxm,fxOwn>0.?T:T0); k+=e.rgb*e.a*mA.r*(.8+.2*sin(gt*1.7)); }   // glow (the game's emissive pictures and glowing manes)
     else if(fk==4){ float fr=dot(v,n); vec4 ex=texture(fxm,T0); vec2 mv=vec2(0.,tm*-10.); float sm=smoothstep(.1,.8,.5*(texture(fxm,P.xy*.2+mv).a+texture(fxm,P.zy*.2+mv).a)); float cr=ex.r*smoothstep(.6,.2,fr)*2.*clamp(sm,.8,1.)+sm*ex.g*2.+ex.b*clamp(sm,.5,1.); cr*=clamp(ex.r,.8,1.)*.5; k+=mD.rgb*cr+.6*smoothstep(.5,1.,cr)+.4*cr; }   // cracks (GLFracturedHorseShader)
     else if(fk==5){ vec4 ex=texture(fxm,T0); float gr=clamp(pow(max(sin(tm*50.+ex.g*6.2831853),0.),10.),0.,1.)*ex.r,gw=.6*clamp(pow(max(sin(tm*50.),0.),256.),0.,1.)*ex.b,pe=5.*pow(texture(fxm,vec2(T0.x*3.,T0.y*3.+tm*20.)).a,3.5),bl=gr*pe+gw; k=mix(k,mS.rgb,mix(bl,0.,1.-mS.a/255.)); k+=bl*mE.rgb*C; }   // runes (GLRuneTraceShader)
     if(fxcOn>0.){ vec3 dl=k-k0; float y=dot(dl,vec3(.299,.587,.114)); vec3 h=fxc/max(dot(fxc,vec3(.299,.587,.114)),.08); k=k0+(y>0.?y*h:vec3(y)); }   // the effect in the user's colour
     if(faOn>0.)k=mix(k0,k,texture(fa,T).a); if(faShow>0.)k=mix(k,vec3(1.,.35,.68),texture(fa,T).a*.4);   // the effect only where it is painted (an "Effect area" layer)
     if(mkT>0.)k=mix(k,vec3(1.,.35,.68),mq(T)*mix(.13,.5,slOn>0.?texture(sl,T).r:1.));
     if(tipOn>0.&&ring.w>0.){ vec3 m=normalize(N); float q=tp(P,m,1.); if(sym>.5)q=max(q,tp(P*vec3(-1,1,1),m*vec3(-1,1,1),tipOn>1.5?-1.:1.)); k=mix(k,tc,q*.85); }
     if(ring.w>0.){ float d=length(P-ring.xyz); if(sym>.5)d=min(d,length(P-ring.xyz*vec3(-1,1,1))); float w=max(fwidth(d),1e-5); float q=1.-smoothstep(w*.8,w*1.9,abs(d-ring.w)); float q2=1.-smoothstep(w*1.6,w*3.,abs(d-ring.w)); k=mix(k,vec3(.14,.17,.38),q2*.55); k=mix(k,vec3(1.,.98,.94),q); }
     k=line(k,tx,ty); o=vec4(k,a); }`],
  shadow: [`#version 300 es
   uniform mat4 vp; uniform vec4 b; out vec2 q; void main(){ q=vec2(gl_VertexID&1,gl_VertexID>>1)*2.-1.; gl_Position=vp*vec4(b.x+q.x*b.z,0.002,b.y+q.y*b.w,1); }`,
   H + `in vec2 q; uniform float k; out vec4 o; void main(){ float d=length(q); o=vec4(vec3(.17,.17,.36),1.)*smoothstep(1.,.15,d)*k; }`],
  // for every pixel of the view: place on the horse, direction, place on the picture
  probe: [MESHV, H + `in vec3 P,N; in vec2 T; uniform sampler2D map; uniform vec3 eye; uniform float cut,id; layout(location=0) out vec4 a; layout(location=1) out vec4 b;
   vec2 oct(vec3 n){ n/=abs(n.x)+abs(n.y)+abs(n.z); return n.z>=0.?n.xy:(1.-abs(n.yx))*vec2(n.x>=0.?1.:-1.,n.y>=0.?1.:-1.); }
   void main(){ vec4 c=texture(map,T); if(cut>1.5?max(c.r,max(c.g,c.b))<.2:cut>.5&&min(c.a,textureLod(map,T,0.).a)<.4)discard; vec3 n=normalize(N); if(dot(n,eye-P)<0.)n=-n; a=vec4(P,id+1.); b=vec4(oct(n),T); }`],
  // paint: every triangle is laid out on the picture, so both sides of a mirrored texture are found
  dab: [UVV, H + `in vec3 P,N; in vec2 T; ${NOISE} uniform vec4 p[24]; uniform vec3 q[24]; uniform int n,type; uniform float hard,size,sym,both; out vec4 o;
   float one(vec3 x,vec3 m,vec4 a,vec4 b,vec3 d){ vec3 u=b.xyz-a.xyz; float L=dot(u,u),t=L>1e-10?clamp(dot(x-a.xyz,u)/L,0.,1.):0.,r=mix(a.w,b.w,t); float k=length(x-a.xyz-u*t); if(k>r)return 0.; return smoothstep(r,r*min(hard,.96),k)*(both>.5?1.:smoothstep(-.25,.15,dot(m,d))); }
   void main(){ float v=0.; vec3 m=normalize(N); vec3 s=vec3(-1,1,1); for(int i=0;i<n;i++){ int j=max(i-1,0); if(i==0&&n>1)continue; v=max(v,one(P,m,p[j],p[i],q[i])); if(sym>.5)v=max(v,one(P*s,m*s,p[j],p[i],q[i])); } if(v<=0.)discard; o=vec4(v*grain(P,type,size)); }`],
  dabFlat: [FLATV, H + `in vec2 X; ${NOISE} uniform vec4 p[24]; uniform int n,type; uniform float hard,size; uniform vec2 dim; out vec4 o;
   void main(){ vec2 x=X; float v=0.; for(int i=0;i<n;i++){ int j=max(i-1,0); if(i==0&&n>1)continue; vec2 a=p[j].xy*dim,u=p[i].xy*dim-a; float L=dot(u,u),t=L>1e-6?clamp(dot(x-a,u)/L,0.,1.):0.,r=mix(p[j].w,p[i].w,t)*dim.x,k=length(x-a-u*t); v=max(v,smoothstep(r,r*min(hard,.96),k)); } if(v<=0.)discard; o=vec4(v*grain(vec3(x/dim.x*3.,.37),type,size)); }`],
  // picture brushes and stamps: the picture is laid flat on the skin at every point (q = towards you, u = its top edge)
  tip: [UVV, H + `in vec3 P,N; in vec2 T; uniform sampler2D tip; uniform vec4 p[24]; uniform vec3 q[24],u[24]; uniform int n; uniform float hard,sym,both,letters; out vec4 o;
   float one(vec3 x,vec3 m,int i,float s,float w){ vec3 d=x-p[i].xyz,f=q[i],a=cross(f,u[i]); float r=p[i].w; vec2 t=vec2(dot(d,a)*s,-dot(d,u[i]))/r*.5+.5; if(any(greaterThan(abs(t-.5),vec2(.5))))return 0.; float z=abs(dot(d,f))/r; if(z>1.)return 0.;
     return textureLod(tip,t,log2(max(w/(2.*r)*float(textureSize(tip,0).x),1.))).r*smoothstep(1.,.7,z)*(both>.5?1.:smoothstep(-.1,.2,dot(m,f))); }
   void main(){ vec3 m=normalize(N),s=vec3(-1,1,1); float v=1.,w=max(length(dFdx(P)),length(dFdy(P))); for(int i=0;i<n;i++){ v*=1.-one(P,m,i,1.,w); if(sym>.5)v*=1.-one(P*s,m*s,i,letters>.5?-1.:1.,w); } v=1.-v; if(v<=0.)discard; o=vec4(v); }`],
  tipFlat: [FLATV, H + `in vec2 X; uniform sampler2D tip; uniform float turned; uniform vec4 p[24]; uniform vec3 u[24]; uniform int n; uniform vec2 dim; out vec4 o;
   void main(){ float v=1.; for(int i=0;i<n;i++){ vec2 d=(X-p[i].xy*dim)/(p[i].w*dim.x),t=vec2(dot(d,u[i].xy),dot(d,vec2(-u[i].y,u[i].x)))*.5+.5; if(turned>.5)t.x=1.-t.x; if(all(lessThan(abs(t-.5),vec2(.5))))v*=1.-textureLod(tip,t,log2(max(float(textureSize(tip,0).x)/(2.*p[i].w*dim.x),1.))).r; } v=1.-v; if(v<=0.)discard; o=vec4(v); }`],
  // the brush ring on the other side, over the flat picture
  ringTwin: [`#version 300 es
   layout(location=0) in vec2 uv; layout(location=1) in vec2 mu; uniform vec4 box; out vec2 M; void main(){ M=mu; gl_Position=vec4(box.xy+uv*box.zw,0,1); }`, H + `in vec2 M; uniform vec4 ring; uniform vec2 dim; out vec4 o; void main(){ float d=length((M-ring.xy)*vec2(1.,dim.y/dim.x)),w=max(fwidth(d),1e-6),q=1.-smoothstep(w*.8,w*1.9,abs(d-ring.w)),q2=(1.-smoothstep(w*1.6,w*3.,abs(d-ring.w)))*.6; float a=max(q,q2); if(a<=0.)discard; o=vec4(mix(vec3(.14,.17,.38),vec3(1.),q)*a,a); }`],
  // a stencil, moved from its own layout to the layout of this horse
  stencil: [`#version 300 es
   layout(location=0) in vec2 uv; layout(location=1) in vec2 su; layout(location=2) in vec2 coat; layout(location=3) in float seam; uniform sampler2D img; out vec2 S,K; void main(){ S=su; K=vec2(max(textureLod(img,su,0.).r,textureLod(img,coat,0.).r),seam); gl_Position=vec4(uv*2.-1.,0,1); }`, H + `in vec2 S,K; uniform sampler2D img; out vec4 o; void main(){ o=vec4(K.y>.5?K.x:texture(img,S).r); }`],
  // the game's picture in the layout where both sides have their own place (unfold.js). f = how many times wider, r = one single piece, from and to
  widen: [QUAD, H + `uniform sampler2D a; uniform float f,page; uniform vec2 dim; out vec4 o; void main(){ vec2 t=gl_FragCoord.xy/dim; t.x*=f; o=t.x<1.?textureLod(a,t,0.):page>0.&&t.x<2.?textureLod(a,vec2(2.-t.x,t.y),0.):vec4(0); }`],
  piece: [QUAD, H + `uniform sampler2D a; uniform usampler2D edge; uniform vec4 r; uniform vec3 to; uniform float f; uniform vec2 dim; out vec4 o; void main(){ if(texelFetch(edge,ivec2(gl_FragCoord.xy),0).x==0u)discard; vec2 t=gl_FragCoord.xy/dim*vec2(f,1.)*64.-to.xy; if(to.z>0.)t.x=r.z-t.x; o=textureLod(a,(r.xy+t)/64.,0.); }`],
  // a picture that only has the game's part, put over one that has both sides
  half: [QUAD, H + `uniform sampler2D a,b; uniform float f; uniform vec2 dim; out vec4 o; void main(){ vec2 t=gl_FragCoord.xy/dim; o=t.x*f<1.?textureLod(a,vec2(t.x*f,t.y),0.):textureLod(b,t,0.); }`],
  // the blank horse: all white, see-through parts stay see-through
  white: [QUAD, H + `uniform sampler2D a; out vec4 o; void main(){ o=vec4(1,1,1,texelFetch(a,ivec2(gl_FragCoord.xy),0).a); }`],
  // a picture lying on the horse. front: what is in front, seen along the way the picture looks; decal: the picture, put onto the texture of the horse below it
  front: [MESHV, H + `in vec3 P,N; in vec2 T; uniform sampler2D map; uniform float cut; out vec4 o; void main(){ if(cut>.5&&textureLod(map,T,0.).a<.4)discard; o=vec4(P,1); }`],
  decal: [UVV, H + `in vec3 P,N; in vec2 T; uniform mat4 vp; uniform sampler2D img,pos; uniform vec3 c,ax,ay,z; uniform vec2 size; uniform float lim,deep,two; out vec4 o;
   void main(){ float f=dot(normalize(N),z); if(two>.5)f=1.; if(f<.17)discard; vec3 q=P-c; vec2 t=vec2(dot(q,ax),-dot(q,ay))/size+.5,gx=dFdx(t),gy=dFdy(t),e=max(fwidth(t),vec2(1e-6)),k=clamp((.5-abs(t-.5))/e+.5,0.,1.); if(k.x*k.y<=0.||abs(dot(q,z))>deep)discard;
     ivec2 n=textureSize(pos,0),x=ivec2(((vp*vec4(P,1)).xy*.5+.5)*vec2(n)); float d=1e9; for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){ vec4 a=texelFetch(pos,clamp(x+ivec2(i,j),ivec2(0),n-1),0); if(a.w>0.)d=min(d,length(a.xyz-P)); } if(d>lim/f)discard;
     vec4 v=textureGrad(img,t,gx,gy)*k.x*k.y*smoothstep(.17,.32,f); if(v.a<=0.)discard; o=v; }`],
  // copy and paste. cutout: the picture inside the selection; seen: that as it looks on the horse from here; land: a copied piece lying over the view, put onto the picture of the horse below it
  cutout: [QUAD, H + `uniform sampler2D a,sl; uniform float al; out vec4 o; void main(){ ivec2 x=ivec2(gl_FragCoord.xy); vec4 c=texelFetch(a,x,0); float q=texelFetch(sl,x,0).r*(al>.5?c.a:1.); o=vec4(c.rgb*q,q); }`],
  seen: [MESHV, H + `in vec3 P,N; in vec2 T; uniform sampler2D map,cp; uniform float cut; out vec4 o; void main(){ float a=1.; if(cut>.5){ float q=min(texture(map,T).a,textureLod(map,T,0.).a); a=clamp((q-.42)/max(fwidth(q),.0001)+.5,0.,1.); if(q<.3)discard; } o=texture(cp,T)*a; }`],
  land: [UVV, H + `in vec3 P,N; in vec2 T; uniform mat4 vp; uniform sampler2D img,pos; uniform vec2 scr; uniform vec3 mx,my; uniform float sym,lim; out vec4 o;
   vec4 f(vec3 p){ vec4 c=vp*vec4(p,1); if(c.w<=0.)return vec4(0); vec2 s=c.xy/c.w*.5+.5; if(any(greaterThan(abs(s-.5),vec2(.5))))return vec4(0); ivec2 x=ivec2(s*scr); float d=1e9; for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){ vec4 a=texelFetch(pos,clamp(x+ivec2(i,j),ivec2(0),ivec2(scr)-1),0); if(a.w>0.)d=min(d,length(a.xyz-p)); }
     vec3 q=vec3(s.x*scr.x,(1.-s.y)*scr.y,1.); vec2 t=vec2(dot(mx,q),dot(my,q)); vec4 v=texture(img,t); return d<lim&&all(lessThan(abs(t-.5),vec2(.5)))?v:vec4(0); }
   void main(){ vec4 v=f(P); if(sym>.5){ vec4 w=f(P*vec3(-1,1,1)); if(w.a>v.a)v=w; } if(v.a<=0.)discard; o=v; }`],
  landFlat: [QUAD, H + `uniform sampler2D img; uniform vec4 box; uniform vec2 dim; uniform vec3 mx,my; out vec4 o; void main(){ vec3 q=vec3(box.xy+gl_FragCoord.xy/dim*box.zw,1.); vec2 t=vec2(dot(mx,q),dot(my,q)); vec4 v=texture(img,t); o=all(lessThan(abs(t-.5),vec2(.5)))?v:vec4(0); }`],
  spreadAll: [QUAD, H + `uniform sampler2D a; uniform usampler2D edge; out vec4 o; void main(){ uvec4 e=texelFetch(edge,ivec2(gl_FragCoord.xy),0); o=e.x>0u?texelFetch(a,ivec2(e.xy)-1,0):vec4(0); }`],
  scaled: [QUAD, H + `uniform sampler2D a; uniform vec2 dim; out vec4 o; void main(){ o=textureLod(a,gl_FragCoord.xy/dim,0.); }`],
  spread: [QUAD, H + `uniform sampler2D a; uniform usampler2D edge; out vec4 o; void main(){ uvec4 e=texelFetch(edge,ivec2(gl_FragCoord.xy),0); o=vec4(e.x>0u?texelFetch(a,ivec2(e.xy)-1,0).r:0.); }`],
  // lasso: every piece of the picture that can be seen inside the drawn line (pos = what each point of the view shows)
  sel: [UVV, H + `in vec3 P,N; in vec2 T; uniform mat4 vp; uniform sampler2D poly,pos; uniform vec2 scr; uniform float sym,lim; out vec4 o;
   float f(vec3 p){ vec4 c=vp*vec4(p,1); if(c.w<=0.)return 0.; vec2 s=c.xy/c.w*.5+.5; if(any(greaterThan(abs(s-.5),vec2(.5))))return 0.; float q=texture(poly,vec2(s.x,1.-s.y)).r; if(q<=0.)return 0.; ivec2 x=ivec2(s*scr); float d=1e9; for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){ vec4 a=texelFetch(pos,clamp(x+ivec2(i,j),ivec2(0),ivec2(scr)-1),0); if(a.w>0.)d=min(d,length(a.xyz-p)); } return d<lim?q:0.; }
   void main(){ float v=f(P); if(sym>.5)v=max(v,f(P*vec3(-1,1,1))); o=vec4(v); }`],
  selFlat: [FLATV, H + `in vec2 X; uniform sampler2D poly; uniform vec2 dim; out vec4 o; void main(){ o=vec4(texture(poly,X/dim).r); }`],
  selMix: [QUAD, H + `uniform sampler2D a,b; uniform int m; out vec4 o; void main(){ ivec2 x=ivec2(gl_FragCoord.xy); float p=texelFetch(a,x,0).r,q=texelFetch(b,x,0).r; o=vec4(m==1?max(p,q):m==2?p*(1.-q):m==3?1.-p:q); }`],
  // fill: everything, or only colours close to the one clicked
  fill: [UVV, H + `in vec3 P,N; in vec2 T; ${NOISE} uniform sampler2D img; uniform vec3 ref; uniform float tol,size; uniform int type; out vec4 o;
   void main(){ float v=1.; if(tol<.999){ vec3 c=texelFetch(img,ivec2(gl_FragCoord.xy),0).rgb,d=c-ref; float y=dot(d,vec3(.299,.587,.114)); vec3 h=d-y; float k=sqrt(y*y*.55+dot(h,h)*1.6),t=tol*tol*1.15+.015; v=1.-smoothstep(t*.8,t*1.25+.01,k); } o=vec4(v*grain(P,type,size)); }`],
  seed: [UVV, H + `in vec3 P,N; in vec2 T; out uvec4 o; void main(){ o=uvec4(uvec2(gl_FragCoord.xy)+1u,0,1); }`],
  jump: [QUAD, H + `uniform usampler2D a; uniform int s; out uvec4 o;
   void main(){ ivec2 x=ivec2(gl_FragCoord.xy),z=textureSize(a,0); uvec4 b=texelFetch(a,x,0); float m=b.x>0u?length(vec2(b.xy)-1.-vec2(x)):1e9; for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){ ivec2 y=x+ivec2(i,j)*s; if(y.x<0||y.y<0||y.x>=z.x||y.y>=z.y)continue; uvec4 c=texelFetch(a,y,0); if(c.x==0u)continue; float d=length(vec2(c.xy)-1.-vec2(x)); if(d<m){m=d;b=c;} } o=m<14.?b:uvec4(0); }`],
  // add the stroke to the layer. tool 0 paint, 1 eraser, 2 blend
  commit: [QUAD, H + `uniform sampler2D lay,st,soft; uniform usampler2D edge; uniform vec3 col; uniform sampler2D mk,sl,mild; uniform float op,useEdge,mkOn,slOn,area; uniform int tool; out vec4 o;
   void main(){ ivec2 x=ivec2(gl_FragCoord.xy),y=x; vec4 l=texelFetch(lay,x,0); float a; if(useEdge>.5){ uvec4 e=texelFetch(edge,x,0); if(e.x>0u)y=ivec2(e.xy)-1; a=e.x>0u?texelFetch(st,ivec2(e.xy)-1,0).r:0.; } else a=texelFetch(st,x,0).r; float in_=1.; if(mkOn!=0.){ float q=texelFetch(mk,x,0).r; in_=mkOn<0.?1.-q:q; } if(slOn>0.)in_*=texelFetch(sl,x,0).r; a*=in_*op;
     if(tool==1){o=l*(1.-a);return;} vec3 c=col; if(tool==2){ vec4 m=texelFetch(mild,y,0); c=m.rgb; if(m.a<.5){ vec2 t=1./vec2(textureSize(lay,0)),u=gl_FragCoord.xy*t; vec4 s=vec4(0); for(int i=0;i<16;i++){ float g=float(i)*2.4,r=sqrt(float(i)+.5)*2.2; vec4 q=textureLod(soft,u+vec2(cos(g),sin(g))*r*t,1.5); s+=vec4(area>.5?q.aaa:q.rgb,1.);} c=s.rgb/s.a; }
       if(area>.5){ vec3 k=l.a>.01?l.rgb/l.a:col; o=mix(l,vec4(k,1.)*c.r,a); return; } }
     o=vec4(c*a,a)+l*(1.-a); }`],
  // blend: the colours are mixed on the horse itself, not on the flat picture, so they also run over seams and from strand to strand.
  // softPos: where points of the picture lie on the horse and how much skin each stands for (off = moved out along the skin, so the two sides of an ear or a leg stay apart);
  // softPut: these points gathered in a fine 3D grid (kept as slices side by side); softMix: the grid blurred along one axis; softGet: back onto the picture
  softPos: [UVV, H + `in vec3 P,N; in vec2 T; uniform float off; out vec4 o; void main(){ vec3 a=dFdx(P),b=dFdy(P); o=vec4(P+normalize(N)*off,max(length(cross(a,b)),1e-9)); }`],
  softPut: [`#version 300 es
   precision highp float; precision highp int; uniform sampler2D pos,img; uniform vec3 lo; uniform float cell,lod,area,see; uniform ivec3 n; uniform int cols; uniform vec2 dim; flat out vec4 c;
   void main(){ ivec2 z=textureSize(pos,0),x=ivec2(gl_VertexID%z.x,gl_VertexID/z.x); vec4 p=texelFetch(pos,x,0); gl_PointSize=1.; gl_Position=vec4(2,2,2,1); c=vec4(0); if(p.w<=0.)return; ivec3 g=clamp(ivec3(floor((p.xyz-lo)/cell)),ivec3(0),n-1); vec4 k=textureLod(img,(vec2(x)+.5)/vec2(z),lod); float w=min(p.w/(cell*cell),1.)*(see>.5?max(k.a*k.a,.0005):1.); c=vec4(area>.5?k.aaa:k.rgb,1.)*w; gl_Position=vec4((vec2(g.xy+ivec2(g.z%cols,g.z/cols)*n.xy)+.5)/dim*2.-1.,0,1); }`,
   H + `flat in vec4 c; out vec4 o; void main(){ o=c; }`],
  softMix: [QUAD, H + `uniform sampler2D a; uniform ivec3 n,ax; uniform int cols; uniform float s; out vec4 o; void main(){ ivec2 x=ivec2(gl_FragCoord.xy),t=x/n.xy; ivec3 g=ivec3(x-t*n.xy,t.x+t.y*cols); o=vec4(0); if(t.x>=cols||g.z>=n.z)return; for(int i=-5;i<=5;i++){ ivec3 q=g+ax*i; if(any(lessThan(q,ivec3(0)))||any(greaterThanEqual(q,n)))continue; o+=texelFetch(a,q.xy+ivec2(q.z%cols,q.z/cols)*n.xy,0)*exp(-.5*float(i*i)/(s*s)); } }`],
  softGet: [UVV, H + `in vec3 P,N; in vec2 T; uniform sampler2D a; uniform vec3 lo; uniform ivec3 n; uniform int cols; uniform float cell,off; uniform vec2 dim; out vec4 o; vec4 at(vec2 p,int z){ return textureLod(a,(p+vec2(ivec2(z%cols,z/cols)*n.xy))/dim,0.); }
   void main(){ vec3 g=(P+normalize(N)*off-lo)/cell; int z=int(floor(g.z-.5)); vec4 c=mix(at(g.xy,z),at(g.xy,z+1),fract(g.z-.5)); if(c.a<1e-5)discard; o=vec4(c.rgb/c.a,1.); }`],
  // morph, step 1: how far every point of the picture is dragged (in picture pixels), from a drag on the skin. c = where the pointer is now + size, v = how far it came
  // points that lie on several places of the horse get the middle of what those places say
  morph: [UVV, H + `in vec3 P,N; in vec2 T; uniform vec4 c; uniform vec3 v,q; uniform float sym,both; out vec4 o;
   vec4 one(vec3 x,vec3 m,vec3 a,vec3 b){ float k=length(x-c.xyz)/c.w; if(k>=1.)return vec4(0); float w=1.-k*k; w*=w*(both>.5?1.:smoothstep(-.25,.15,dot(m,q))); float A=dot(a,a),B=dot(a,b),C=dot(b,b),D=A*C-B*B; if(w<=0.||D<=1e-6*A*C)return vec4(0); vec2 g=vec2(dot(a,v),dot(b,v)),d=vec2(C*g.x-B*g.y,A*g.y-B*g.x)/D; float l=length(d); if(l>64.)d*=64./l; return vec4(d*w*w,0,w); }
   void main(){ vec3 a=dFdx(P),b=dFdy(P),m=normalize(N),s=vec3(-1,1,1); o=one(P,m,a,b); if(sym>.5)o+=one(P*s,m*s,a*s,b*s); if(o.a<=0.)discard; }`],
  morphFlat: [FLATV, H + `in vec2 X; uniform vec4 c; uniform vec3 v; uniform vec2 dim; out vec4 o; void main(){ float k=length(X-c.xy*dim)/(c.w*dim.x),w=max(1.-k*k,0.); w*=w; mat2 J=mat2(dFdx(X),dFdy(X)); vec2 q=v.xy*dim; float D=determinant(J); if(abs(D)>1e-4)q=inverse(J)*q; o=vec4(q*w*w,0,w); }`],
  // step 2: add that to what this drag did before. off = where every pixel comes from, as a distance
  morphAdd: [QUAD, H + `uniform sampler2D off,by,mk,sl; uniform usampler2D edge; uniform float useEdge,mkOn,slOn; out vec4 o; vec2 at(ivec2 p){ return texelFetch(off,clamp(p,ivec2(0),textureSize(off,0)-1),0).xy; }
   void main(){ ivec2 x=ivec2(gl_FragCoord.xy),z=textureSize(off,0),s=x; vec2 was=at(x); o=vec4(was,0,0); if(useEdge>.5){ uvec4 e=texelFetch(edge,x,0); if(e.x==0u)return; s=ivec2(e.xy)-1; } vec4 t=texelFetch(by,s,0); if(t.a<1e-5)return; float i=1.; if(mkOn!=0.){ float q=texelFetch(mk,x,0).r; i=mkOn<0.?1.-q:q; } if(slOn>0.)i*=texelFetch(sl,x,0).r; vec2 d=t.xy/t.a*i; if(d==vec2(0))return;
     vec2 X=vec2(x),M=vec2(z-1),p=clamp(X-d,vec2(0),M); if(useEdge>.5){ for(int k=0;k<4;k++){ uvec4 e=texelFetch(edge,ivec2(p+.5),0); if(e.x>0u){ if(ivec2(e.xy)-1!=ivec2(p+.5))p=vec2(e.xy)-1.; break; } d*=.5; p=clamp(X-d,vec2(0),M); } }
     ivec2 b=ivec2(floor(p)); vec2 f=p-vec2(b); vec2 w=mix(mix(at(b),at(b+ivec2(1,0)),f.x),mix(at(b+ivec2(0,1)),at(b+ivec2(1,1)),f.x),f.y); o=vec4(clamp(p+w,vec2(0),M)-X,0,0); }`],
  // step 3: the picture itself, always taken from how it was when the drag began so it stays sharp
  moved: [QUAD, H + `uniform sampler2D a,off; out vec4 o; vec4 g(ivec2 p){ return texelFetch(a,clamp(p,ivec2(0),textureSize(a,0)-1),0); } vec4 w4(float t){ return vec4(((-.5*t+1.)*t-.5)*t,(1.5*t-2.5)*t*t+1.,((-1.5*t+2.)*t+.5)*t,(.5*t-.5)*t*t); }
   void main(){ ivec2 x=ivec2(gl_FragCoord.xy); vec2 d=texelFetch(off,x,0).xy; if(dot(d,d)<1e-6){ o=g(x); return; } vec2 p=vec2(x)+d; ivec2 b=ivec2(floor(p)); vec4 u=w4(p.x-float(b.x)),v=w4(p.y-float(b.y)),s=vec4(0),lo=vec4(1),hi=vec4(0); for(int j=0;j<4;j++)for(int i=0;i<4;i++){ vec4 c=g(b+ivec2(i-1,j-1)); s+=c*u[i]*v[j]; if(i>0&&i<3&&j>0&&j<3){ lo=min(lo,c); hi=max(hi,c); } } o=clamp(s,lo,hi); }`],
  tune: [QUAD, H + `uniform sampler2D a; uniform vec4 g; out vec4 o;
   void main(){ vec4 x=texelFetch(a,ivec2(gl_FragCoord.xy),0); vec3 c=x.rgb; float q=g.x*6.2831853; const vec3 k=vec3(.57735); c=c*cos(q)+cross(k,c)*sin(q)+k*dot(k,c)*(1.-cos(q)); float l=dot(c,vec3(.299,.587,.114)); c=mix(vec3(l),c,1.+g.y); c=(c-.5)*(1.+g.w)+.5; c=g.z>0.?c+(1.-c)*g.z:c*(1.+g.z); o=vec4(clamp(c,0.,1.),x.a); }`],
  blend: [QUAD, H + `uniform sampler2D b,c,ref; uniform float op; uniform int m; out vec4 o;
   void main(){ ivec2 u=ivec2(gl_FragCoord.xy); vec4 x=texelFetch(b,u,0),y=texelFetch(c,u,0); float a=y.a*op; if(a<=0.){o=x;return;} vec3 s=y.rgb/y.a,d=x.rgb,r=s; const vec3 k=vec3(.299,.587,.114);
     if(m==1){ vec2 t=(vec2(u)+.5)/vec2(textureSize(ref,0)); float l=dot(textureLod(ref,t,0.).rgb,k),g=dot(textureLod(ref,t,4.5).rgb,k); r=clamp(s*clamp((l+.07)/(g+.07),.4,1.8),0.,1.); }
     else if(m==2)r=d*s; else if(m==3)r=1.-(1.-d)*(1.-s); else if(m==4)r=mix(2.*d*s,1.-2.*(1.-d)*(1.-s),step(.5,d)); else if(m==5)r=clamp(s+dot(d,k)-dot(s,k),0.,1.);
     o=vec4(mix(d,r,a),x.a); }`],
  copy: [QUAD, H + `uniform sampler2D a; out vec4 o; void main(){ o=texelFetch(a,ivec2(gl_FragCoord.xy),0); }`],
  flat: [`#version 300 es
   uniform vec4 box; out vec2 T; void main(){ vec2 q=vec2(gl_VertexID&1,gl_VertexID>>1); T=q; gl_Position=vec4(box.xy+q*box.zw,0,1); }`,
   H + `in vec2 T; uniform sampler2D map,mk,tip,sl,fa; uniform float faShow; uniform vec4 ring; uniform vec2 dim,rt; uniform vec3 tc; uniform float al,mkOn,mkT,tipOn,slOn; out vec4 o; float mq(vec2 t){ float q=texture(mk,t).r; return mkOn<0.?1.-q:q; } float sq(vec2 t){ return (mkOn!=0.?mq(t):1.)*(slOn>0.?texture(sl,t).r:1.); }
   vec3 line(vec3 k,vec2 a,vec2 b){ if(slOn<=0.&&mkOn==0.)return k; float lo=1.,hi=0.,lo2=1.,hi2=0.; for(int i=0;i<12;i++){ float g=float(i)*.5235988; vec2 d=a*cos(g)+b*sin(g); float q=sq(T+d*2.),r=sq(T+d*3.2); lo=min(lo,q); hi=max(hi,q); lo2=min(lo2,r); hi2=max(hi2,r); } if(hi>=.12&&lo<.12)return mod(gl_FragCoord.x+gl_FragCoord.y,16.)<8.?vec3(1.):vec3(.84,.1,.42); return hi2>=.12&&lo2<.12?mix(k,vec3(.1,.08,.22),.75):k; }
   void main(){ vec2 tx=dFdx(T),ty=dFdy(T); vec4 c=texture(map,T); vec2 g=floor(gl_FragCoord.xy/9.); vec3 k=mix(vec3(mod(g.x+g.y,2.)>.5?.93:.86),c.rgb,al>.5?c.a:1.);
     if(faShow>0.)k=mix(k,vec3(1.,.35,.68),texture(fa,T).a*.4);
     if(mkT>0.)k=mix(k,vec3(1.,.35,.68),mq(T)*mix(.13,.5,slOn>0.?texture(sl,T).r:1.));
     if(tipOn>0.&&ring.w>0.){ vec2 d=(T-ring.xy)*vec2(1.,dim.y/dim.x)/ring.w,t=vec2(dot(d,rt),dot(d,vec2(-rt.y,rt.x)))*.5+.5; if(all(lessThan(abs(t-.5),vec2(.5))))k=mix(k,tc,textureLod(tip,t,1.).r*.85); }
     if(ring.w>0.){ float d=length((T-ring.xy)*vec2(1.,dim.y/dim.x)),w=max(fwidth(d),1e-6); k=mix(k,vec3(.14,.17,.38),.6*(1.-smoothstep(w*1.6,w*3.,abs(d-ring.w)))); k=mix(k,vec3(1.),1.-smoothstep(w*.8,w*1.9,abs(d-ring.w))); } k=line(k,tx,ty); o=vec4(k,1); }`],
  wire: [`#version 300 es
   layout(location=2) in vec2 uv; uniform vec4 box; void main(){ gl_Position=vec4(box.xy+uv*box.zw,0,1); }`, H + `out vec4 o; void main(){ o=vec4(.9,.23,.72,1.)*.35; }`],
};
// the second one is no longer offered; layers of older paintings that have it keep their look
export const BLENDS = ['Normal', 'Keep coat detail', 'Darken (multiply)', 'Lighten (screen)', 'Contrast (overlay)', 'Colour only'];
const mul = (a, b) => { const o = new Float32Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + j] * b[i * 4 + k]; o[i * 4 + j] = s; } return o; };
const norm = v => { const l = Math.hypot(...v) || 1; return v.map(x => x / l); }, cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const look = (e, t) => { const z = norm(e.map((x, i) => x - t[i])), x = norm(cross([0, 1, 0], z)), y = cross(z, x); return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, e), -dot(y, e), -dot(z, e), 1]); };
const persp = (f, a, n, r) => { const t = 1 / Math.tan(f / 2); return new Float32Array([t / a, 0, 0, 0, 0, t, 0, 0, 0, 0, (r + n) / (n - r), -1, 0, 0, 2 * r * n / (n - r), 0]); };

for (const n of ['dabFlat', 'tipFlat', 'selFlat', 'morphFlat']) PROG[n + '2'] = [TWINV, PROG[n][1]];
// the two sides of a horse. For the triangles of these parts: [place on the picture, place of the opposite point] for each corner. Triangles with nothing opposite (a mane that lies on one side) are left out
export function twinOf(M, L) {
  const {V, I} = M, T = []; for (const p of L) for (let t = p.s; t < p.s + p.c; t += 3) { const c = [0, 1, 2].map(k => { const i = I[t + k] * 8; return [V[i], V[i + 1], V[i + 2], V[i + 3], V[i + 4], V[i + 5], V[i + 6], V[i + 7]]; }), a = c[0], b = c[1].map((v, i) => v - a[i]), e = c[2].map((v, i) => v - a[i]), n = norm([3, 4, 5].map(i => c[0][i] + c[1][i] + c[2][i])), bb = b[0] * b[0] + b[1] * b[1] + b[2] * b[2], ee = e[0] * e[0] + e[1] * e[1] + e[2] * e[2], be = b[0] * e[0] + b[1] * e[1] + b[2] * e[2]; T.push({c, a, b, e, n, bb, ee, be, D: bb * ee - be * be, hair: p.kind === 'hair'}); }
  const S = .05, G = new Map(), cell = v => Math.floor(v / S), key = (x, y, z) => (x + 512) * 1048576 + (y + 512) * 1024 + z + 512;
  T.forEach((t, i) => { if (t.D < 1e-16) return; const lo = [0, 1, 2].map(k => cell(Math.min(t.c[0][k], t.c[1][k], t.c[2][k]))), hi = [0, 1, 2].map(k => cell(Math.max(t.c[0][k], t.c[1][k], t.c[2][k]))); for (let x = lo[0]; x <= hi[0]; x++) for (let y = lo[1]; y <= hi[1]; y++) for (let z = lo[2]; z <= hi[2]; z++) { const k = key(x, y, z), g = G.get(k); if (g) g.push(i); else G.set(k, [i]); } });
  const uv = (t, x, y, z) => { const dx = x - t.a[0], dy = y - t.a[1], dz = z - t.a[2], pb = dx * t.b[0] + dy * t.b[1] + dz * t.b[2], pe = dx * t.e[0] + dy * t.e[1] + dz * t.e[2]; return [(pb * t.ee - pe * t.be) / t.D, (pe * t.bb - pb * t.be) / t.D]; };
  // how far a point is from the triangle
  const far = (t, x, y, z) => { let [u, v] = uv(t, x, y, z), m = 1e9; const at = (u, v) => Math.hypot(t.a[0] + t.b[0] * u + t.e[0] * v - x, t.a[1] + t.b[1] * u + t.e[1] * v - y, t.a[2] + t.b[2] * u + t.e[2] * v - z); if (u >= 0 && v >= 0 && u + v <= 1) return at(u, v); const q = Math.max(0, Math.min(1, ((x - t.a[0]) * t.b[0] + (y - t.a[1]) * t.b[1] + (z - t.a[2]) * t.b[2]) / t.bb)), r = Math.max(0, Math.min(1, ((x - t.a[0]) * t.e[0] + (y - t.a[1]) * t.e[1] + (z - t.a[2]) * t.e[2]) / t.ee)), f = [0, 1, 2].map(i => t.e[i] - t.b[i]), w = Math.max(0, Math.min(1, ((x - t.a[0] - t.b[0]) * f[0] + (y - t.a[1] - t.b[1]) * f[1] + (z - t.a[2] - t.b[2]) * f[2]) / (f[0] * f[0] + f[1] * f[1] + f[2] * f[2]))); m = Math.min(at(q, 0), at(0, r), at(1 - w, w)); return m; };
  const out = []; for (const t of T) {
    const c = t.c, x = -(c[0][0] + c[1][0] + c[2][0]) / 3, y = (c[0][1] + c[1][1] + c[2][1]) / 3, z = (c[0][2] + c[1][2] + c[2][2]) / 3; let best = null, m = t.hair ? .07 : .12;
    for (const w of t.hair ? [1] : [1, 5]) { if (best) break; if (w > 1) m = .3; for (let i = cell(x) - w; i <= cell(x) + w; i++) for (let j = cell(y) - w; j <= cell(y) + w; j++) for (let k = cell(z) - w; k <= cell(z) + w; k++) for (const q of G.get(key(i, j, k)) || []) { const o = T[q], turn = 1 - (o.n[1] * t.n[1] + o.n[2] * t.n[2] - o.n[0] * t.n[0]); if (turn * .05 >= m) continue; const s = far(o, x, y, z) + turn * .05; if (s < m) { m = s; best = o; } } }
    if (best) for (const p of c) { const [u, v] = uv(best, -p[0], p[1], p[2]); out.push(p[6], p[7], best.a[6] + best.b[6] * u + best.e[6] * v, best.a[7] + best.b[7] * u + best.e[7] * v); }
  } return new Float32Array(out);
}
export class Engine {
  constructor(canvas) {
    const gl = this.gl = canvas.getContext('webgl2', {antialias: true, alpha: true, premultipliedAlpha: true, powerPreference: 'high-performance'});
    if (!gl) throw new Error('This computer\'s graphics driver does not support WebGL 2.');
    gl.getExtension('EXT_color_buffer_float'); this.aniso = gl.getExtension('EXT_texture_filter_anisotropic');
    this.canvas = canvas; this.P = {}; this.vao0 = gl.createVertexArray(); this.tmp = new Map(); this.maxTex = Math.min(gl.getParameter(gl.MAX_TEXTURE_SIZE), 8192);
    this.cam = {yaw: .95, pitch: .1, dist: 6, at: [0, 1.2, 0]}; this.flat = {on: false, z: 1, x: 0, y: 0, wire: false, alpha: false, doc: null};
    this.show = {body: true, hair: true}; this.fxOn = {}; this.fxTex = {}; this.fullLight = false; this.ring = null; this.sym = false; this.stale = true; this.dirty = true;
  }
  prog(n) {
    let p = this.P[n]; if (p) return p; const gl = this.gl, [v, f] = PROG[n], o = gl.createProgram();
    for (const [t, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const q = gl.createShader(t); gl.shaderSource(q, s); gl.compileShader(q); if (!gl.getShaderParameter(q, gl.COMPILE_STATUS)) throw new Error(n + ': ' + gl.getShaderInfoLog(q)); gl.attachShader(o, q); }
    gl.linkProgram(o); if (!gl.getProgramParameter(o, gl.LINK_STATUS)) throw new Error(n + ': ' + gl.getProgramInfoLog(o));
    p = this.P[n] = {o, u: {}}; const c = gl.getProgramParameter(o, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < c; i++) { const a = gl.getActiveUniform(o, i); p.u[a.name.replace('[0]', '')] = {l: gl.getUniformLocation(o, a.name), t: a.type}; }
    return p;
  }
  use(n, U) {
    const gl = this.gl, p = this.prog(n); gl.useProgram(p.o); let unit = 0;
    for (const k in U) { const u = p.u[k], v = U[k]; if (!u) continue;
      switch (u.t) {
        case gl.FLOAT: gl.uniform1f(u.l, v); break; case gl.INT: gl.uniform1i(u.l, v); break; case gl.INT_VEC3: gl.uniform3iv(u.l, v); break; case gl.FLOAT_VEC2: gl.uniform2fv(u.l, v); break; case gl.FLOAT_VEC3: gl.uniform3fv(u.l, v); break; case gl.FLOAT_VEC4: gl.uniform4fv(u.l, v); break;
        case gl.FLOAT_MAT4: gl.uniformMatrix4fv(u.l, false, v); break; default: gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, v); gl.uniform1i(u.l, unit++);
      } }
  }
  // ---- pictures
  tex(w, h, fmt = 'RGBA8', mip = false) {
    const gl = this.gl, t = gl.createTexture(), near = fmt !== 'RGBA8'; gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, mip ? Math.floor(Math.log2(Math.max(w, h))) + 1 : 1, gl[fmt], w, h);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, near ? gl.NEAREST : mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, near ? gl.NEAREST : gl.LINEAR); if (mip && this.aniso) gl.texParameterf(gl.TEXTURE_2D, this.aniso.TEXTURE_MAX_ANISOTROPY_EXT, 8);
    const f = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    if (fmt.endsWith('UI')) gl.clearBufferuiv(gl.COLOR, 0, [0, 0, 0, 0]); else gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); return {t, f, w, h};
  }
  free(x) { if (x) { this.gl.deleteTexture(x.t); this.gl.deleteFramebuffer(x.f); } }
  temp(w, h, k, fmt, mip) { const n = [w, h, k].join(); let t = this.tmp.get(n); if (!t) { for (const [m, x] of [...this.tmp]) if (m.endsWith(',' + k)) { this.free(x); this.tmp.delete(m); } this.tmp.set(n, t = this.tex(w, h, fmt, mip)); } return t; }
  into(x) { const gl = this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, x ? x.f : null); gl.viewport(0, 0, x ? x.w : this.canvas.width, x ? x.h : this.canvas.height); }
  pass(n, U, x) { const gl = this.gl; this.into(x); gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); gl.bindVertexArray(this.vao0); this.use(n, U); gl.drawArrays(gl.TRIANGLES, 0, 3); }
  mips(x) { const gl = this.gl; gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, x.t); gl.generateMipmap(gl.TEXTURE_2D); }
  upload(src, w, h) {
    const gl = this.gl, x = this.tex(w, h, 'RGBA8', true); gl.bindTexture(gl.TEXTURE_2D, x.t); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    if (src.length) gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, src instanceof Uint8Array ? src : new Uint8Array(src.buffer)); else gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, src);
    gl.generateMipmap(gl.TEXTURE_2D); return x;
  }
  read(x) { const gl = this.gl, o = new Uint8Array(x.w * x.h * 4); gl.bindFramebuffer(gl.FRAMEBUFFER, x.f); gl.readPixels(0, 0, x.w, x.h, gl.RGBA, gl.UNSIGNED_BYTE, o); return o; }
  // ---- models
  // the places of a shape file as the app shows them: every horse as high as the others, looking the same way
  measure(info) { const d = info.hi.map((x, i) => x - info.lo[i]), turn = info.turn || 0, k = 2.5 / Math.max(d[1], .6 * Math.max(d[0], d[2])), cx = (info.lo[0] + info.hi[0]) / 2, cz = (info.lo[2] + info.hi[2]) / 2, off = turn && turn !== 2 || Math.abs(cx) * k > .3 ? cx : 0, y0 = info.lo[1], c = Math.cos(turn * Math.PI / 2), s = Math.sin(turn * Math.PI / 2);
    return (V, w) => { for (let i = 0; i < V.length; i += w) { const x = (V[i] - off) * k, y = (V[i + 1] - y0) * k, z = (V[i + 2] - cz) * k, a = V[i + 3], b = V[i + 5]; V[i] = x * c + z * s; V[i + 1] = y; V[i + 2] = -x * s + z * c; V[i + 3] = a * c + b * s; V[i + 5] = -a * s + b * c; } return V; }; }
  shape(info, buf) { const [nv, ni] = new Uint32Array(buf, 0, 2), V = this.measure(info)(new Float32Array(buf.slice(8, 8 + nv * 32)), 8), I = new Uint32Array(buf, 8 + nv * 32, ni); return unfold(V, I, info.parts, info.parts.filter((p, i) => p.k === 'body' && info.whole && info.whole.every(w => !w.o || w.o[i] !== w.b) && info.whole.some(w => w.o && i in w.o))); }
  mesh(buf, info, more) {
    const gl = this.gl, {V, I, T0, lay, src} = more ? join(info, (i, b) => this.shape(i, b), buf, ...more, (i, b, P) => this.measure(i)(P, 6)) : this.shape(info, buf);
    const vao = gl.createVertexArray(), vb = gl.createBuffer(), ib = gl.createBuffer(), ob = gl.createBuffer(); gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, ob); gl.bufferData(gl.ARRAY_BUFFER, T0, gl.STATIC_DRAW); gl.enableVertexAttribArray(3); gl.vertexAttribPointer(3, 2, gl.FLOAT, false, 8, 0); gl.bindBuffer(gl.ARRAY_BUFFER, vb); gl.bufferData(gl.ARRAY_BUFFER, V, gl.STATIC_DRAW); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, I, gl.STATIC_DRAW);
    for (const [l, n, o] of [[0, 3, 0], [1, 3, 12], [2, 2, 24]]) { gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, n, gl.FLOAT, false, 32, o); } gl.bindVertexArray(null);
    const boxOf = L => { const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; for (const p of L) for (let i = p.s; i < p.s + p.c; i++) for (let j = 0; j < 3; j++) { const v = V[I[i] * 8 + j]; if (v < lo[j]) lo[j] = v; if (v > hi[j]) hi[j] = v; } return {lo, hi}; };
    return {id: info.id, info, V, I, T0, lay, src, vao, vb, ib, ob, box: boxOf(info.parts), boxOf};
  }
  freeMesh(m) { const gl = this.gl; gl.deleteVertexArray(m.vao); gl.deleteBuffer(m.vb); gl.deleteBuffer(m.ib); gl.deleteBuffer(m.ob); if (m.lines) gl.deleteBuffer(m.lines); if (m.svao) { gl.deleteVertexArray(m.svao); gl.deleteBuffer(m.sb); } }
  // scene = {mesh, parts: [{s, c, kind, doc, on, cut: see-through hair, glow: light}]}
  set(scene) { this.scene = scene; this.stale = this.dirty = true; }
  live() { const s = this.scene; return s ? s.parts.filter(p => p.on && p.doc && this.show[p.kind]) : []; }
  doc(src, w, h, o) { return Object.assign({base: this.upload(src, w, h), w, h, layers: [], active: 0, tune: [0, 0, 0, 0], final: null, painted: false}, o); }
  // the layout of a model's coat or hair, or null where it is the same as in the game
  layOf(M, kind) { const l = M && M.lay[kind]; return l && l.f > 1 ? l : null; }
  // a picture in the game's layout -> the same picture with a place for both sides. mip: for a whole coat, not for a layer of paint
  widen(x, M, kind, mip) {
    const l = this.layOf(M, kind); if (!l) return x; const gl = this.gl, w = Math.round(x.w * l.f), h = x.h, dim = [w, h], o = this.tex(w, h, 'RGBA8', mip); this.pass('widen', {a: x.t, f: l.f, page: l.page ? 1 : 0, dim}, o);
    if (l.rects.length) { const e = this.seeds(w, h, M, M.info.parts.filter(p => p.k === kind)), k = w / l.f / 64; gl.enable(gl.SCISSOR_TEST); for (const [x0, y0, a, b, x1, y1, flip] of l.rects) { gl.scissor(Math.round(x1 * k), Math.round(y1 * h / 64), Math.round(a * k), Math.round(b * h / 64)); this.pass('piece', {a: x.t, edge: e.t, r: [x0, y0, a, b], to: [x1, y1, flip], f: l.f, dim}, o); } gl.disable(gl.SCISSOR_TEST); this.free(e); }
    if (mip) this.mips(o); return o;
  }
  // a coat read from a file: the game's picture is changed to the new layout first
  coat(src, w, h, M, kind, o) { const d = this.doc(src, w, h, o), x = this.widen(d.base, M, kind, true); if (x !== d.base) { this.free(d.base); d.base = x; d.w = x.w; } return d; }
  // a picture x that only covers the game's part, over the picture d has now
  halfOver(x, d, M, kind) { const l = this.layOf(M, kind), w = Math.round(x.w * l.f), o = this.tex(w, x.h, 'RGBA8', true); this.pass('half', {a: x.t, b: d ? this.picture(d).t : this.blank().t, f: l.f, dim: [w, x.h]}, o); this.mips(o); return o; }
  freeDoc(d) { for (const x of [d.base, d.final, d.tuned, d.edge, d.mask, d.sel, ...d.layers.map(l => l.x)]) this.free(x); d.base = d.final = d.tuned = d.edge = d.mask = d.maskKey = d.sel = null; if (this.sels) this.sels.delete(d); d.layers = []; }
  layer(d, name) { const l = {name, x: this.tex(d.w, d.h), op: 1, mode: 0, on: true}; d.layers.splice(d.layers.length ? d.active + 1 : 0, 0, l); d.active = d.layers.indexOf(l); return l; }
  picture(d) { return d.final || d.base; }
  compose(d, over) {
    this.dirty = true; const plain = d.tune.every(x => !x); if (plain && !d.layers.length) { this.free(d.final); d.final = null; return; }
    if (!d.final) d.final = this.tex(d.w, d.h, 'RGBA8', true); let ref = d.base;
    if (!plain) { d.tuned = d.tuned || this.tex(d.w, d.h, 'RGBA8', true); const k = d.tune.join(); if (d.tuneKey !== k) { this.pass('tune', {a: d.base.t, g: d.tune}, d.tuned); this.mips(d.tuned); d.tuneKey = k; } ref = d.tuned; }
    const L = d.layers.filter(l => l.on && l.op > 0 && !l.fa); let from = ref, under;   // under: what a layer lies on, with everything painted below it
    L.forEach((l, i) => { const to = i === L.length - 1 ? d.final : this.temp(d.w, d.h, i % 2 ? 'c2' : 'c1', 'RGBA8'); if (l.mode === 1 && from !== ref) { under = this.temp(d.w, d.h, 'under', 'RGBA8', true); this.pass('copy', {a: from.t}, under); this.mips(under); } else under = ref; this.pass('blend', {b: from.t, c: (over && over.l === l ? over.x : l.x).t, ref: under.t, op: l.op, m: l.mode}, to); from = to; });
    if (!L.length) this.pass('copy', {a: ref.t}, d.final); this.mips(d.final);
  }
  // nearest used pixel, so paint runs a little over the edge of every piece of the picture and no seams show
  edges(d) {
    const L = this.live().filter(p => p.doc === d), k = this.scene.mesh.id + ':' + L.map(p => p.s).join(); if (d.edge && d.edgeKey === k) return d.edge; this.free(d.edge);
    d.edgeKey = k; return d.edge = this.seeds(d.w, d.h, this.scene.mesh, L);
  }
  seeds(w, h, M, L) {
    const gl = this.gl; let a = this.tex(w, h, 'RGBA16UI'), b = this.tex(w, h, 'RGBA16UI'); this.into(a); gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); this.use('seed', {}); this.draw(L, M);
    for (const s of [8, 4, 2, 1, 1]) { this.pass('jump', {a: a.t, s}, b); [a, b] = [b, a]; } this.free(b); return a;
  }
  draw(L, M = this.scene.mesh) { const gl = this.gl; gl.bindVertexArray(M.vao); for (const p of L) gl.drawElements(gl.TRIANGLES, p.c, gl.UNSIGNED_INT, p.s * 4); }
  // paint both sides? For stamps with letters the other side is turned over again, so they can be read there too
  both2() { return this.sym ? 1 : 0; }
  // for every triangle of this picture: where on the picture the opposite side of the horse is. Made once for each model
  twin(d) {
    const M = this.scene.mesh, L = this.scene.parts.filter(p => p.on && p.doc === d && !p.glow), k = L.map(p => p.s).join(); M.twins ||= new Map(); let t = M.twins.get(k); if (t !== undefined) return t; const gl = this.gl, a = twinOf(M, L); if (!a.length) { M.twins.set(k, null); return null; }
    t = {vao: gl.createVertexArray(), n: a.length / 4}; gl.bindVertexArray(t.vao); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, a, gl.STATIC_DRAW); for (const l of [0, 1]) { gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, 2, gl.FLOAT, false, 16, l * 8); } gl.bindVertexArray(null); M.twins.set(k, t); return t;
  }
  // a flat tool (n) once more on the other side, added to x. how: the way it is added, as [equation, from, to]
  other(d, n, U, x, fmt, how) {
    const t = this.sym && this.twin(d); if (!t) return; const gl = this.gl, a = this.temp(d.w, d.h, 'twinA' + fmt, fmt), b = this.temp(d.w, d.h, 'twinB' + fmt, fmt), e = this.edges(d), sum = fmt !== 'R8';
    this.into(a); gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendEquation(sum ? gl.FUNC_ADD : gl.MAX); gl.blendFunc(gl.ONE, gl.ONE); gl.bindVertexArray(t.vao); this.use(n + '2', U); gl.drawArrays(gl.TRIANGLES, 0, t.n);
    this.pass('spreadAll', {a: a.t, edge: e.t}, b); this.into(x); gl.enable(gl.BLEND); gl.blendEquation(how[0]); gl.blendFunc(how[1], how[2]); gl.bindVertexArray(this.vao0); this.use('copy', {a: b.t}); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.blendEquation(gl.FUNC_ADD); gl.disable(gl.BLEND);
  }
  // ---- strokes. o = {tool, color, op, hard, type, size, both, flat}
  begin(d, o) {
    const gl = this.gl; if (!d.layers.length || d.layers[d.active].pic) this.layer(d, 'Paint ' + (d.layers.length + 1)); const l = d.layers[d.active]; this.into(this.temp(d.w, d.h, 'stroke', 'R8')); gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); let soft = null;
    if (o.tool === 2) soft = this.asSeen(d, l, l.x);
    return this.st = {d, l, o, pts: [], last: null, went: 0, soft, x: this.tex(d.w, d.h), any: false, mask: this.inMask(d)};
  }
  // what gets blended: the coat as it looks now, or where the effect is
  asSeen(d, l, x) { const t = this.temp(d.w, d.h, 'soft', 'RGBA8', true); this.pass('copy', {a: (l.fa ? x : this.picture(d)).t}, t); this.mips(t); return t; }
  // blend, going on: every now and then what is blended so far becomes the new start, so going over a place again blends it more
  further(s) {
    let q = s.last, r = 0; for (const p of s.pts) { if (q) s.went += Math.hypot(...p.p.map((x, i) => x - q.p[i])); q = p; r = p.r; }
    if (!s.mild) { s.went = 0; return this.blended(s, s.pts[0].r * (s.o.flat ? 5 : 1)); } if (s.went < r * 1.5) return; s.went = 0; const {d} = s, gl = this.gl;
    if (!s.keep) s.keep = this.tex(d.w, d.h); this.pass('copy', {a: s.x.t}, s.keep); s.lay = s.keep; this.into(this.temp(d.w, d.h, 'stroke', 'R8')); gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); this.asSeen(d, s.l, s.keep); this.blended(s, r * (s.o.flat ? 5 : 1));
  }
  // the whole picture blended, made before the brush uses it. r = brush size on the horse, how far it blends follows it and the strength
  blended(s, r) {
    const gl = this.gl, {d, l, o, soft} = s, L = this.live().filter(p => p.doc === d), M = this.scene.mesh, out = this.temp(d.w, d.h, 'mild', 'RGBA8'); this.into(out); gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); s.mild = out; s.amount = 1; if (!L.length) return;
    const want = Math.min(r * .42, .2) * o.op, B = M.boxOf(L), size = c => B.hi.map((x, i) => Math.ceil((x - B.lo[i] + 4 * 1.7 * c + 2.4 * 1.7 * c) / c) + 2); let cell = Math.max(want / 1.7, .004), n = size(cell); while (n[0] * n[1] * n[2] > 3e6) n = size(cell *= 1.08);
    const reach = cell * 1.7, off = o.both ? 0 : reach * 1.2, lo = B.lo.map(x => x - reach * 3.2 - cell), cols = Math.max(1, Math.min(n[2], Math.round(Math.sqrt(n[0] * n[1] * n[2]) / n[0]))), dim = [cols * n[0], Math.ceil(n[2] / cols) * n[1]]; s.amount = Math.min(1, want / reach);
    const k = Math.min(1, Math.sqrt(Math.max(6e4, Math.min(1e6, 400 / (cell * cell))) / (d.w * d.h))), w = Math.round(d.w * k), h = Math.round(d.h * k), pos = this.temp(w, h, 'softPos', 'RGBA32F'), zero = [0, 0, 0, 0]; let a = this.temp(...dim, 'softA', 'RGBA16F'), b = this.temp(...dim, 'softB', 'RGBA16F');
    for (const x of [a, b]) { gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, x.t); for (const f of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, f, gl.LINEAR); }
    const U = {lo, cell, n, cols, dim, off}; gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); this.into(pos); gl.clearBufferfv(gl.COLOR, 0, zero); this.use('softPos', U); this.draw(L);
    this.into(a); gl.clearBufferfv(gl.COLOR, 0, zero); gl.enable(gl.BLEND); gl.blendEquation(gl.FUNC_ADD); gl.blendFunc(gl.ONE, gl.ONE); gl.bindVertexArray(this.vao0); this.use('softPut', {...U, pos: pos.t, img: soft.t, lod: Math.max(0, -Math.log2(k)), area: l.fa ? 1 : 0, see: !l.fa && L.some(p => p.cut) ? 1 : 0}); gl.drawArrays(gl.POINTS, 0, w * h); gl.disable(gl.BLEND);
    for (const ax of [[1, 0, 0], [0, 1, 0], [0, 0, 1]]) { this.pass('softMix', {...U, a: a.t, ax, s: 1.7}, b); [a, b] = [b, a]; }
    this.into(out); this.use('softGet', {...U, a: a.t}); this.draw(L);
  }
  add(p) { this.st.pts.push(p); this.dirty = true; }
  cut() { if (this.st) { this.flush(); this.st.last = null; } }          // the pointer left the horse: start a new piece of the same stroke
  flush() {
    const s = this.st; if (!s || !s.pts.length) return; if (s.morph) return this.flushMorph(); if (s.soft) this.further(s); if (s.o.tip) return this.flushTips(); const gl = this.gl, {d, o} = s, Q = s.last ? [s.last, ...s.pts] : s.pts; s.last = s.pts[s.pts.length - 1]; s.pts = []; s.any = true;
    this.into(this.temp(d.w, d.h, 'stroke', 'R8')); gl.enable(gl.BLEND); gl.blendEquation(gl.MAX); gl.blendFunc(gl.ONE, gl.ONE); gl.disable(gl.DEPTH_TEST);
    for (let i = 0; i < Q.length; i += 23) {
      const part = Q.slice(i, i + 24); if (i && part.length < 2) break; const p = new Float32Array(96), q = new Float32Array(72); part.forEach((x, j) => { p.set([...x.p, x.r], j * 4); q.set(x.n || [0, 1, 0], j * 3); });
      const U = {p, q, n: part.length, type: o.type, hard: o.hard, size: o.size, sym: this.both2(), both: o.both ? 1 : 0, dim: [d.w, d.h]};
      if (o.flat) { gl.bindVertexArray(this.vao0); this.use('dabFlat', U); gl.drawArrays(gl.TRIANGLES, 0, 3); const x = this.temp(d.w, d.h, 'stroke', 'R8'); this.other(d, 'dabFlat', U, x, 'R8', [gl.MAX, gl.ONE, gl.ONE]); this.into(x); gl.enable(gl.BLEND); gl.blendEquation(gl.MAX); gl.blendFunc(gl.ONE, gl.ONE); } else { this.use('dab', U); this.draw(this.live().filter(x => x.doc === d)); }
    }
    gl.blendEquation(gl.FUNC_ADD); gl.disable(gl.BLEND); this.applyStroke();
  }
  applyStroke() {
    const s = this.st, {d, o} = s; const edge = o.flat ? this.none || (this.none = this.tex(1, 1, 'RGBA16UI')) : this.edges(d);
    this.pass('commit', {lay: (s.lay || s.l.x).t, st: this.temp(d.w, d.h, 'stroke', 'R8').t, soft: (s.soft || s.l.x).t, edge: edge.t, mild: (s.mild || this.blank()).t, area: s.l.fa ? 1 : 0, col: o.color, op: s.mild ? s.amount : o.op, useEdge: o.flat ? 0 : 1, tool: o.tool, ...s.mask, ...this.selView(d)}, s.x); this.compose(d, {l: s.l, x: s.x});
  }
  // ---- morph: drags the coat and everything painted on it. o = {both, flat}; add({p: here, v: how far it came, n, r})
  beginMorph(d, o) { return this.st = {d, o, morph: true, pts: [], any: false, mask: this.inMask(d), L: [...d.layers], old: [d.base, ...d.layers.map(l => l.x)]}; }
  flushMorph() {
    const s = this.st, gl = this.gl, {d, o} = s, Q = s.pts; if (!Q.length) return; s.pts = []; const edge = o.flat ? this.none || (this.none = this.tex(1, 1, 'RGBA16UI')) : this.edges(d), by = this.temp(d.w, d.h, 'drag', 'RGBA16F'), sel = this.selView(d);
    if (!s.any) { s.any = true; s.a = this.tex(d.w, d.h, 'RG32F'); s.b = this.tex(d.w, d.h, 'RG32F'); d.base = this.tex(d.w, d.h, 'RGBA8', true); for (const l of s.L) l.x = this.tex(d.w, d.h); }
    for (const x of Q) {
      const U = {c: [...x.p, x.r], v: x.v, q: x.n || [0, 1, 0], sym: this.both2(), both: o.both ? 1 : 0, dim: [d.w, d.h]};
      if (o.flat) { this.pass('morphFlat', U, by); this.other(d, 'morphFlat', U, by, 'RGBA16F', [gl.FUNC_ADD, gl.ONE, gl.ONE]); } else { this.into(by); gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendEquation(gl.FUNC_ADD); gl.blendFunc(gl.ONE, gl.ONE); this.use('morph', U); this.draw(this.live().filter(p => p.doc === d)); gl.disable(gl.BLEND); }
      this.pass('morphAdd', {off: s.a.t, by: by.t, edge: edge.t, useEdge: o.flat ? 0 : 1, ...s.mask, ...sel}, s.b); [s.a, s.b] = [s.b, s.a];
    }
    this.pass('moved', {a: s.old[0].t, off: s.a.t}, d.base); this.mips(d.base); s.L.forEach((l, i) => this.pass('moved', {a: s.old[i + 1].t, off: s.a.t}, l.x)); d.tuneKey = null; this.compose(d);
  }
  endMorph() { const s = this.st; this.flushMorph(); this.st = null; if (!s.any) return null; this.free(s.a); this.free(s.b); s.d.painted = s.d.morphed = true; this.stale = true; return {k: 'morph', d: s.d, L: s.L, x: s.old}; }
  // undo and redo: h.x = the other version of the coat and of every layer
  swapMorph(h) { const d = h.d, now = [d.base, ...h.L.map(l => l.x)]; d.base = h.x[0]; h.L.forEach((l, i) => l.x = h.x[i + 1]); h.x = now; d.tuneKey = null; this.compose(d); this.stale = true; }
  // ---- picture brushes: img = grey picture, white = paint
  tipTex(img) { const gl = this.gl, x = this.upload(img, img.width, img.height); gl.bindTexture(gl.TEXTURE_2D, x.t); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); return x; }
  // the picture's top edge for a place on the skin: upright on your screen, then turned by the angle
  upright(n, a) { const {y, z} = this.axes(), f = v => { const k = dot(v, n); return v.map((x, i) => x - n[i] * k); }; let u = f(y); if (Math.hypot(...u) < .15) u = f(z); u = norm(u); const r = cross(n, u), c = Math.cos(a), s = Math.sin(a); return u.map((x, i) => x * c + r[i] * s); }
  flushTips() {
    const s = this.st, gl = this.gl, {d, o} = s, Q = o.single ? s.pts.slice(-1) : s.pts; s.pts = []; s.any = true; this.into(this.temp(d.w, d.h, 'stroke', 'R8')); if (o.single) gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]);
    gl.enable(gl.BLEND); gl.blendEquation(gl.FUNC_ADD); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_COLOR); gl.disable(gl.DEPTH_TEST);
    for (let i = 0; i < Q.length; i += 24) {
      const part = Q.slice(i, i + 24), p = new Float32Array(96), q = new Float32Array(72), u = new Float32Array(72); part.forEach((x, j) => { p.set([...x.p, x.r], j * 4); q.set(x.n || [0, 0, 1], j * 3); u.set(x.u, j * 3); });
      const U = {tip: o.tip.t, p, q, u, n: part.length, hard: o.hard, sym: this.both2(), both: o.both ? 1 : 0, letters: o.letters ? 1 : 0, dim: [d.w, d.h]};
      if (o.flat) { gl.bindVertexArray(this.vao0); this.use('tipFlat', U); gl.drawArrays(gl.TRIANGLES, 0, 3); const x = this.temp(d.w, d.h, 'stroke', 'R8'); this.other(d, 'tipFlat', o.letters ? {...U, turned: 1} : U, x, 'R8', [gl.FUNC_ADD, gl.ONE, gl.ONE_MINUS_SRC_COLOR]); this.into(x); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_COLOR); } else { this.use('tip', U); this.draw(this.live().filter(x => x.doc === d)); }
    }
    gl.disable(gl.BLEND); this.applyStroke();
  }
  // ---- stencils. st = {key, img: picture, inv}; a horse's own layout is made once and kept until something changes
  setStencil(st) { this.sten = st; this.dirty = true; }
  mask(d) {
    const st = this.sten, M = this.scene && this.scene.mesh; if (!st || !M || !M.sims) return null; const L = this.live().filter(p => p.doc === d && p.kind === 'body'); if (!L.length) return null; const k = [st.key, M.id, L.map(p => p.s)].join(':'); if (d.maskKey === k) return d.mask;
    const gl = this.gl; if (!M.svao) this.lay(M);
    const edge = this.edges(d), t = this.temp(d.w, d.h, 'mask', 'R8'); this.into(t); gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); this.use('stencil', {img: st.img.t}); gl.bindVertexArray(M.svao); for (const p of L) gl.drawArrays(gl.TRIANGLES, p.s, p.c);
    if (!d.mask) { d.mask = this.soft8(d.w, d.h); } this.pass('spread', {a: t.t, edge: edge.t}, d.mask); d.maskKey = k; return d.mask;
  }
  // where every corner is in the stencils' own layout. Where both sides of a horse share one piece of the picture, both get the stencil of the left side
  // A triangle that lies across a seam of that layout has no place of its own there: it runs from the colour at one corner to the next (seam = 1).
  // Corners under the tail and between the hind legs can land on the tail's or the soles' own piece: there the nearest corner on the coat counts too (coat). Hooves keep their own edge
  seams(M) {
    const sims = M.sims.slice(), torn = new Uint8Array(M.I.length), at = new Map(), key = i => { const v = M.I[i] * 8; return Math.round(M.V[v] * 2000) + ',' + Math.round(M.V[v + 1] * 2000) + ',' + Math.round(M.V[v + 2] * 2000); }, uv = i => M.sims[i * 2] * 65536 + M.sims[i * 2 + 1];
    for (const p of M.info.parts) if (p.k === 'body') for (let i = p.s; i < p.s + p.c; i++) { const k = key(i); let c = at.get(k); if (!c) at.set(k, c = new Map()); c.set(uv(i), (c.get(uv(i)) || 0) + 1); }
    for (const c of at.values()) { let b = 0, n = 0; for (const [u, k] of c) if (k > n) { n = k; b = u; } c.own = n > 1 || c.size === 1 ? b : -1; }
    const parts = M.info.parts.filter(p => p.k === 'body'), xy = u => [Math.floor(u / 65536) / 32, u % 65536 / 64], off = u => { const [x, y] = xy(u); return x > 1206 && x < 1570 && y > 425 && y < 599 && (y > 469 && y < 555 || x > 1330); }, foot = u => { const [x, y] = xy(u); return x > 500 && (y < 48 || y > 976); }, coat = sims.slice(), near = new Map();
    for (const p of parts) for (let t = p.s; t < p.s + p.c; t += 3) { const C = [0, 1, 2].map(k => at.get(key(t + k))); for (const c of C) for (const o of C) if (c !== o) (c.by ||= new Set()).add(o); }
    let front = [...at.values()].filter(c => c.own >= 0 && !off(c.own)); for (const c of front) near.set(c, c.own); for (let ring = 0; ring < 2; ring++) { const next = []; for (const c of front) for (const o of c.by || []) if (!near.has(o)) { near.set(o, near.get(c)); next.push(o); } front = next; }
    for (const p of parts) for (let t = p.s; t < p.s + p.c; t += 3) { const C = [0, 1, 2].map(k => at.get(key(t + k))), O = C.map(c => c.own), u = k => [M.sims[(t + k) * 2] / 32768, M.sims[(t + k) * 2 + 1] / 65536], far = (a, b) => Math.hypot(u(a)[0] - u(b)[0], u(a)[1] - u(b)[1]) > .3, lost = O.map((o, k) => off(o >= 0 ? o : uv(t + k))), some = lost.some(x => x) && !lost.every(x => x); if ([0, 1, 2].some(k => foot(uv(t + k)))) continue;
      if (!some && O.every((o, k) => o === uv(t + k)) && !far(0, 1) && !far(1, 2) && !far(2, 0)) continue;
      for (let k = 0; k < 3; k++) { const own = O[k] >= 0 ? O[k] : uv(t + k), c = lost[k] && near.has(C[k]) ? near.get(C[k]) : own, i = (t + k) * 2; torn[t + k] = 1; sims[i] = Math.floor(own / 65536); sims[i + 1] = own % 65536; coat[i] = Math.floor(c / 65536); coat[i + 1] = c % 65536; } }
    return {sims, torn, coat};
  }
  lay(M) {
    const gl = this.gl, n = M.I.length, a = new Float32Array(n * 7), {sims, torn, coat} = this.seams(M), K = 256, at = (i, k) => M.V[M.I[i] * 8 + k], mid = (t, k) => (at(t, k) + at(t + 1, k) + at(t + 2, k)) / 3, w = x => Math.min(K - 1, Math.floor((x - Math.floor(x)) * K));
    for (const p of M.info.parts) { if (p.k !== 'body') continue; const used = new Uint8Array(K * K), A = [], B = [];
      for (let t = p.s; t < p.s + p.c; t += 3) { if (mid(t, 0) < 0) continue; const u = [0, 1, 2].map(k => [at(t + k, 6), at(t + k, 7)]), m = Math.max(2, Math.ceil(Math.max(Math.hypot(u[0][0] - u[1][0], u[0][1] - u[1][1]), Math.hypot(u[1][0] - u[2][0], u[1][1] - u[2][1]), Math.hypot(u[2][0] - u[0][0], u[2][1] - u[0][1])) * K * 1.5)); for (let i = 0; i <= m; i++) for (let j = 0; j <= m - i; j++) { const x = i / m, y = j / m, z = 1 - x - y; used[w(u[0][1] * x + u[1][1] * y + u[2][1] * z) * K + w(u[0][0] * x + u[1][0] * y + u[2][0] * z)] = 1; } }
      for (let t = p.s; t < p.s + p.c; t += 3) (mid(t, 0) < 0 && used[w(mid(t, 7)) * K + w(mid(t, 6))] ? A : B).push(t); let o = p.s;
      for (const [L, flip] of [[A, 1], [B, 0]]) for (const t of L) for (let k = 0; k < 3; k++, o++) { const i = (t + k) * 2, v = q => flip ? 1 - q[i + 1] / 65535 : q[i + 1] / 65535; a.set([at(t + k, 6), at(t + k, 7), sims[i] / 65535, v(sims), coat[i] / 65535, v(coat), torn[t + k]], o * 7); } }
    M.svao = gl.createVertexArray(); M.sb = gl.createBuffer(); gl.bindVertexArray(M.svao); gl.bindBuffer(gl.ARRAY_BUFFER, M.sb); gl.bufferData(gl.ARRAY_BUFFER, a, gl.STATIC_DRAW); for (const l of [0, 1, 2, 3]) { gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, l === 3 ? 1 : 2, gl.FLOAT, false, 28, l * 8); } gl.bindVertexArray(null);
  }
  // ---- lasso. poly = white shape on black, as big as the view (or as the flat picture); mode 0 new, 1 add, 2 take away
  soft8(w, h) { const gl = this.gl, t = this.tex(w, h, 'R8'); for (const f of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, f, gl.LINEAR); return t; }
  select(poly, mode, flatDoc) {
    const gl = this.gl, img = this.tipTex(poly), H = flatDoc ? null : this.probe(), docs = flatDoc ? [flatDoc] : [...new Set(this.live().map(p => p.doc))], m = H && this.mats(H.w, H.h), dist = this.cam.dist; this.sels ||= new Set(); if (!mode) this.deselect();
    for (const d of docs) {
      const t = this.temp(d.w, d.h, 'mask', 'R8'), e = this.temp(d.w, d.h, 'mask2', 'R8'), edge = flatDoc ? null : this.edges(d);
      if (flatDoc) { const U = {poly: img.t, dim: [d.w, d.h]}; this.pass('selFlat', U, e); this.other(d, 'selFlat', U, e, 'R8', [gl.MAX, gl.ONE, gl.ONE]); } else { this.into(t); gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); gl.enable(gl.BLEND); gl.blendEquation(gl.MAX); gl.blendFunc(gl.ONE, gl.ONE); gl.disable(gl.DEPTH_TEST); this.use('sel', {vp: m.vp, poly: img.t, pos: this.pb.A.t, scr: [H.w, H.h], sym: this.both2(), lim: .012 + dist * .56 / H.h * 4}); this.draw(this.live().filter(p => p.doc === d)); gl.blendEquation(gl.FUNC_ADD); gl.disable(gl.BLEND); this.pass('spread', {a: t.t, edge: edge.t}, e); }
      const n = this.soft8(d.w, d.h); this.pass('selMix', {a: (d.sel || this.blank()).t, b: e.t, m: d.sel ? mode : mode === 2 ? 2 : 0}, n); this.free(d.sel); d.sel = n; n.none = this.empty(n); this.sels.add(d);
    } this.free(img); this.dirty = true;
  }
  // ---- copy and paste. A copied piece = colours already multiplied by how much they cover
  whiten(d) { const x = this.tex(d.w, d.h, 'RGBA8', true); this.pass('white', {a: d.base.t}, x); this.mips(x); this.free(d.base); d.base = x; }
  // what is selected of this picture, as big as the picture
  cutout(d, al) { const x = this.tex(d.w, d.h, 'RGBA8', true); this.pass('cutout', {a: this.picture(d).t, sl: d.sel.t, al: al ? 1 : 0}, x); this.mips(x); return x; }
  // how the copied pieces of the coat or of the hair look on the horse from here: {w, h, k: how much finer than the view, px}
  seen(kind, C) {
    const gl = this.gl, W = this.canvas.clientWidth, K = this.canvas.clientHeight, k = Math.max(1, Math.min(3, 4096 / Math.max(W, K))), w = Math.round(W * k), h = Math.round(K * k), x = this.tex(w, h), z = gl.createRenderbuffer(), m = this.mats(W, K); gl.bindRenderbuffer(gl.RENDERBUFFER, z); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, w, h);
    this.into(x); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, z); gl.depthMask(true); gl.clearBufferfv(gl.DEPTH, 0, [1]); gl.enable(gl.DEPTH_TEST); gl.disable(gl.BLEND); for (const p of this.live()) if (p.kind === kind && !p.glow) { this.use('seen', {vp: m.vp, map: this.picture(p.doc).t, cp: (C.get(p.doc) || this.blank()).t, cut: p.cut ? 1 : 0}); this.draw([p]); }
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, null); gl.deleteRenderbuffer(z); const q = this.read(x), o = new Uint8Array(q.length); for (let y = 0; y < h; y++) o.set(q.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4); this.free(x); return {w, h, k, px: o};
  }
  // a loose piece (img) lands on the horse under it. mx, my: from a point of the view to a place on the piece. Returns [picture, new paint]
  land(img, mx, my, flatDoc, kinds) {
    const gl = this.gl, out = [];
    if (flatDoc) { const d = flatDoc, b = this.flatBox(d), x = this.tex(d.w, d.h); this.pass('landFlat', {img: img.t, box: [b.x, b.y, b.w, b.h], dim: [d.w, d.h], mx, my}, x); return [[d, x]]; }
    const keep = this.show; this.show = {body: keep.body && kinds.includes('body'), hair: keep.hair && kinds.includes('hair')}; this.stale = true;   // the mane does not hide the coat below it
    try { const H = this.probe(), m = this.mats(H.w, H.h); for (const d of new Set(this.live().filter(p => !p.glow).map(p => p.doc))) { const t = this.temp(d.w, d.h, 'land', 'RGBA8'), x = this.tex(d.w, d.h), e = this.edges(d); this.into(t); gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); this.use('land', {vp: m.vp, img: img.t, pos: this.pb.A.t, scr: [H.w, H.h], mx, my, sym: this.both2(), lim: .012 + this.cam.dist * .56 / H.h * 4}); this.draw(this.live().filter(p => p.doc === d)); this.pass('spreadAll', {a: t.t, edge: e.t}, x); out.push([d, x]); } } finally { this.show = keep; this.stale = this.dirty = true; } return out;
  }
  // ---- picture layers. img = {w, h, px: colours already multiplied by how much they cover}; at = where it lies: c middle, x y z the way it looks, s its longer side, a turned by, f -1 flipped left to right, v -1 upside down, w h how far it is stretched to the sides and upwards
  // pictures from before version 1.10 were laid on a horse shown the wrong way round. This keeps them exactly where and how they are on the texture
  picOld(at) { const {x, y, z} = at; return dot(cross(x, y), z) > 0 ? {...at, x: x.map(v => -v), f: -at.f, a: -at.a} : at; }
  picAxes(at) { const c = Math.cos(at.a), s = Math.sin(at.a); return {ax: at.x.map((v, i) => (v * c - at.y[i] * s) * at.f), ay: at.x.map((v, i) => (v * s + at.y[i] * c) * (at.v || 1))}; }
  picSize(img, at) { const k = at.s / Math.max(img.w, img.h); return [img.w * k * (at.w || 1), img.h * k * (at.h || 1)]; }
  picTex(img) {
    this.pics ||= new Map(); let x = this.pics.get(img); if (x) return x; const gl = this.gl; if (this.pics.size > 5) { const [k, o] = this.pics.entries().next().value; this.free(o); this.pics.delete(k); }
    x = this.upload(img.px, img.w, img.h); for (const t of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, t, gl.CLAMP_TO_EDGE); this.pics.set(img, x); return x;
  }
  // puts the picture of such a layer where it belongs now. The mane does not hide the coat below it, nor the other way round
  decal(d, l) {
    const keep = this.show; this.show = {body: true, hair: true}; try {
      const mine = this.live().filter(p => p.doc === d && !p.glow); if (!mine.length) return false; const gl = this.gl, {img, at} = l.pic, N = 1024, size = this.picSize(img, at), R = Math.hypot(...size) * .505, {x, y, z, c} = at, far = 20, tex = this.picTex(img), edge = this.edges(d);
      const vp = new Float32Array([x[0] / R, y[0] / R, -z[0] / far, 0, x[1] / R, y[1] / R, -z[1] / far, 0, x[2] / R, y[2] / R, -z[2] / far, 0, -dot(c, x) / R, -dot(c, y) / R, dot(c, z) / far, 1]);
      const pos = this.temp(N, N, 'front', 'RGBA32F'); if (!pos.z) { pos.z = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, pos.z); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, N, N); gl.bindFramebuffer(gl.FRAMEBUFFER, pos.f); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, pos.z); }
      this.into(pos); gl.depthMask(true); gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); gl.clearBufferfv(gl.DEPTH, 0, [1]); gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST); for (const p of this.live()) if (p.kind === mine[0].kind && !p.glow) { this.use('front', {vp, map: p.doc.base.t, cut: p.cut ? 1 : 0}); this.draw([p]); }
      const t = this.temp(d.w, d.h, 'land', 'RGBA8'); this.into(t); gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); gl.disable(gl.DEPTH_TEST); this.use('decal', {vp, img: tex.t, pos: pos.t, c, z, ...this.picAxes(at), size, two: mine[0].kind === 'hair' ? 1 : 0, lim: .012 + R * 8 / N, deep: .15 + Math.max(...size) * .5}); this.draw(mine); this.pass('spreadAll', {a: t.t, edge: edge.t}, l.x); l.shown = l.pic; return true;
    } finally { this.show = keep; this.dirty = true; }
  }
  // what is under this point of the view, looking only at the coat or only at the hair
  pickOn(kind, x, y) {
    const keep = [this.show, this.hit, this.stale], k = JSON.stringify([kind, this.cam, !!this.mirror, this.canvas.clientWidth, this.canvas.clientHeight]); this.show = {body: kind === 'body', hair: kind === 'hair'};
    try { if (!this.only || this.only.k !== k || this.only.s !== this.scene) { this.stale = true; this.only = {k, s: this.scene, hit: this.probe()}; keep[2] = true; } this.hit = this.only.hit; this.stale = false; return this.hit && this.pick(x, y); } finally { [this.show, this.hit, this.stale] = keep; }
  }
  // a point of the horse's world -> the view, and how big one pixel is there
  onView(p) { const w = this.canvas.clientWidth, h = this.canvas.clientHeight, m = this.mats(w, h).vp, q = [0, 1, 3].map(i => m[i] * p[0] + m[4 + i] * p[1] + m[8 + i] * p[2] + m[12 + i]); return [(q[0] / q[2] * .5 + .5) * w, (.5 - q[1] / q[2] * .5) * h, q[2] * 2 * Math.tan(.275) / h]; }
  scaled(x, w, h) { const o = this.tex(w, h); this.pass('scaled', {a: x.t, dim: [w, h]}, o); return o; }
  clear(x) { const p = this.read(x); for (let i = 3; i < p.length; i += 4) if (p[i]) return false; return true; }
  empty(x) { const p = this.read(x); for (let i = 0; i < p.length; i += 4) if (p[i]) return false; return true; }   // nothing of this picture is selected
  invertSel() { for (const d of this.sels || []) { const n = this.soft8(d.w, d.h); this.pass('selMix', {a: d.sel.t, b: d.sel.t, m: 3}, n); this.free(d.sel); d.sel = n; n.none = this.empty(n); } this.dirty = true; }
  deselect() { for (const d of this.sels || []) { this.free(d.sel); d.sel = null; } if (this.sels) this.sels.clear(); this.dirty = true; }
  // while something is selected, every picture of this horse that has no part in it (the mane, another hairstyle) is outside
  selView(d) { const on = d.sel || this.sels && this.sels.size && this.scene && this.scene.parts.some(p => p.doc && this.sels.has(p.doc)); return {sl: (d.sel || this.blank()).t, slOn: on ? 1 : 0}; }
  // a stencil lies on the body only, so the mane is outside it; nothing can be painted while it is still loading. null = stencils do not fit this animal
  inMask(d) { const m = this.mask(d), M = this.scene && this.scene.mesh, on = this.sten && M && M.sims !== null; return {mk: (m || this.blank()).t, mkOn: on ? this.sten.inv && M.sims ? -1 : 1 : 0}; }
  blank() { return this.one ||= this.tex(1, 1); }
  fill(d, o, rgb, tol) {
    const gl = this.gl, src = this.temp(d.w, d.h, 'soft', 'RGBA8', true); this.pass('copy', {a: this.picture(d).t}, src); this.begin(d, {...o, tool: 0, flat: false});
    this.into(this.temp(d.w, d.h, 'stroke', 'R8')); gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); this.use('fill', {img: src.t, ref: rgb, tol, size: o.size, type: o.type}); this.draw(this.live().filter(x => x.doc === d)); this.st.any = true; this.applyStroke(); return this.end();
  }
  end() { const s = this.st; if (!s) return null; if (s.morph) return this.endMorph(); this.flush(); this.st = null; this.free(s.keep); if (!s.any) { this.free(s.x); return null; } const old = s.l.x; s.l.x = s.x; s.d.painted = true; return {d: s.d, l: s.l, old}; }   // returns what undo needs
  pixel(d, u, v) { const gl = this.gl, x = this.picture(d), o = new Uint8Array(4), w = t => Math.min(Math.max(t - Math.floor(t), 0), .99999); gl.bindFramebuffer(gl.FRAMEBUFFER, x.f); gl.readPixels(Math.floor(w(u) * x.w), Math.floor(w(v) * x.h), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, o); return o; }
  // ---- camera and what is under the pointer
  // The game counts left and right the other way round than WebGL does. So the picture of the horse is turned over here, or it would be a mirror image of the one in the game.
  mats(w, h) { const c = this.cam, e = [c.at[0] - c.dist * Math.cos(c.pitch) * Math.sin(c.yaw), c.at[1] + c.dist * Math.sin(c.pitch), c.at[2] - c.dist * Math.cos(c.pitch) * Math.cos(c.yaw)]; const vp = mul(persp(.55, w / h, c.dist / 60 + .02, c.dist * 4 + 12), look(e, c.at)); return {eye: e, vp: !this.mirror ? mul(new Float32Array([-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]), vp) : vp}; }
  axes() { const e = this.mats(1, 1).eye, z = norm(e.map((x, i) => x - this.cam.at[i])), x = norm(cross([0, 1, 0], z)); return {x: this.mirror ? x : x.map(v => -v), y: cross(z, x), z}; }
  frame(box, aspect, yaw, pitch, pad = 1.1) {
    const c = this.cam; if (yaw !== undefined) { c.yaw = yaw; c.pitch = pitch; } c.at = box.lo.map((x, i) => (x + box.hi[i]) / 2); const {x, y, z} = this.axes(), t = Math.tan(.275); let D = .1;
    for (let i = 0; i < 8; i++) { const p = [0, 1, 2].map(j => (i >> j & 1 ? box.hi[j] : box.lo[j]) - c.at[j]); D = Math.max(D, dot(p, z) + Math.abs(dot(p, y)) / t, dot(p, z) + Math.abs(dot(p, x)) / t / aspect); } c.dist = D * pad; this.stale = this.dirty = true;
  }
  probe() {
    const gl = this.gl, w = this.canvas.clientWidth, h = this.canvas.clientHeight; if (!this.stale && this.hit && this.hit.w === w && this.hit.h === h) return this.hit; if (!w || !h) return null;
    if (!this.pb || this.pb.w !== w || this.pb.h !== h) {
      if (this.pb) { this.free(this.pb.A); this.free(this.pb.B); gl.deleteFramebuffer(this.pb.f); gl.deleteRenderbuffer(this.pb.z); }
      const f = gl.createFramebuffer(), A = this.tex(w, h, 'RGBA32F'), B = this.tex(w, h, 'RGBA32F'), z = gl.createRenderbuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, A.t, 0); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT1, gl.TEXTURE_2D, B.t, 0);
      gl.bindRenderbuffer(gl.RENDERBUFFER, z); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, w, h); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, z); gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1]); this.pb = {f, A, B, z, w, h};
    }
    const m = this.mats(w, h), L = this.live(); gl.bindFramebuffer(gl.FRAMEBUFFER, this.pb.f); gl.viewport(0, 0, w, h); gl.depthMask(true); gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]); gl.clearBufferfv(gl.COLOR, 1, [0, 0, 0, 0]); gl.clearBufferfv(gl.DEPTH, 0, [1]); gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST);
    L.forEach((p, i) => { this.use('probe', {vp: m.vp, eye: m.eye, map: this.picture(p.doc).t, cut: p.glow ? 2 : p.cut ? 1 : 0, id: i}); this.draw([p]); });
    const a = new Float32Array(w * h * 4), b = new Float32Array(w * h * 4); gl.readBuffer(gl.COLOR_ATTACHMENT0); gl.readPixels(0, 0, w, h, gl.RGBA, gl.FLOAT, a); gl.readBuffer(gl.COLOR_ATTACHMENT1); gl.readPixels(0, 0, w, h, gl.RGBA, gl.FLOAT, b); this.stale = false; return this.hit = {a, b, w, h, L};
  }
  pick(x, y) {
    const H = this.probe(); if (!H) return null; x = Math.floor(x); y = H.h - 1 - Math.floor(y); if (x < 0 || y < 0 || x >= H.w || y >= H.h) return null; const i = (y * H.w + x) * 4, id = H.a[i + 3]; if (!id) return null;
    let nx = H.b[i], ny = H.b[i + 1], nz = 1 - Math.abs(nx) - Math.abs(ny); if (nz < 0) [nx, ny] = [(1 - Math.abs(ny)) * (nx >= 0 ? 1 : -1), (1 - Math.abs(nx)) * (ny >= 0 ? 1 : -1)];
    return {part: H.L[id - 1], p: [H.a[i], H.a[i + 1], H.a[i + 2]], n: norm([nx, ny, nz]), uv: [H.b[i + 2], H.b[i + 3]]};
  }
  // ---- flat picture
  flatBox(d) { const w = this.canvas.clientWidth, h = this.canvas.clientHeight, f = this.flat, k = Math.min((w - 60) / d.w, (h - 150) / d.h) * f.z; return {w: d.w * k, h: d.h * k, x: (w - d.w * k) / 2 + f.x, y: (h - d.h * k) / 2 + f.y}; }
  flatUV(d, x, y) { const b = this.flatBox(d); return [(x - b.x) / b.w, (y - b.y) / b.h]; }
  // ---- drawing
  render(force) {
    const gl = this.gl, r = Math.min(devicePixelRatio || 1, 2), w = Math.round(this.canvas.clientWidth * r), h = Math.round(this.canvas.clientHeight * r); if (this.st) this.flush(); if (!w || !h) return;
    if (this.live().some(p => this.fxOf(p).fk >= 3)) { this.clock = performance.now() / 1000; this.dirty = true; }   // galaxy, cracks and runes move
    if (this.canvas.width !== w || this.canvas.height !== h) { this.canvas.width = w; this.canvas.height = h; this.stale = this.dirty = true; } if (!this.dirty && !force) return; this.dirty = false;
    const d = this.flat.doc; if (!this.flat.on || !d) return this.view(null, w, h, [0, 0, 0, 0], !this.fullLight);
    const b = this.flatBox(d), W = this.canvas.clientWidth, K = this.canvas.clientHeight, box = [b.x / W * 2 - 1, 1 - b.y / K * 2, b.w / W * 2, -b.h / K * 2], g = this.ring, mv = this.maskView(d); this.into(null); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); gl.bindVertexArray(this.vao0);
    this.use('flat', {box, map: this.picture(d).t, ring: g && g.flat ? [...g.uv, 0, g.r] : [0, 0, 0, 0], ...this.tipView(g && g.flat ? g : null), ...mv, ...this.selView(d), dim: [d.w, d.h], al: this.flat.alpha ? 1 : 0, ...this.faOf(d)}); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    { const t = this.sym && g && g.flat && this.twin(d); if (t) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.bindVertexArray(t.vao); this.use('ringTwin', {box, ring: [...g.uv, 0, g.r], dim: [d.w, d.h]}); gl.drawArrays(gl.TRIANGLES, 0, t.n); gl.disable(gl.BLEND); } } if (!this.flat.wire) return;
    const M = this.scene.mesh; gl.bindVertexArray(M.vao); if (!M.lines) { const e = new Uint32Array(M.I.length * 2); for (let i = 0; i < M.I.length; i += 3) { const a = M.I[i], c = M.I[i + 1], f = M.I[i + 2]; e.set([a, c, c, f, f, a], i * 2); } M.lines = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, M.lines); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, e, gl.STATIC_DRAW); } else gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, M.lines);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); this.use('wire', {box}); for (const p of this.live()) if (p.doc === d) gl.drawElements(gl.LINES, p.c * 2, gl.UNSIGNED_INT, p.s * 8); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, M.ib); gl.disable(gl.BLEND);
  }
  // the game's effect of this part, if it has one and it is switched on. fxTex: the effect pictures, null while loading
  fxOf(p) { const x = p.doc && !p.glow && p.doc.fx, K = {shiny: 1, metallic: 2, galaxy: 3, fractured: 4, rune: 5, glow: 6}, on = x && this.fxOn[x.k] !== false && (!x.x || this.fxTex[x.x]); return {fk: on ? K[x.k] : 0, fxm: (on && x.x ? this.fxTex[x.x] : on && x.k === 'glow' ? this.picture(p.doc) : this.blank()).t, mD: x && x.D || [1, 1, 1, 1], mA: x && x.A || [1, 1, 1, 1], mS: x && x.S || [0, 0, 0, 1], mE: x && x.E || [0, 0, 0, 1], gc: x && x.G || [.1, .1, .9], gt: this.clock || 0, fxc: x && x.c || [0, 0, 0], fxcOn: on && x.c ? 1 : 0, fxOwn: on && x.x ? 0 : 1, ...this.faOf(p.doc)}; }
  // an "Effect area" layer: the effect shows only where it is painted; pink while that layer is picked
  faOf(d) { const a = d && d.layers.find(l => l.fa && l.on); return {fa: (a ? a.x : this.blank()).t, faOn: a ? 1 : 0, faShow: a && d.layers[d.active] === a ? 1 : 0}; }
  tipView(g) { return g && g.tip ? {tip: g.tip.t, tipOn: g.letters ? 2 : 1, rr: g.rr || [0, 0, 0], ru: g.ru || [0, 0, 0], rt: g.rt || [0, 0], tc: g.color} : {tip: this.blank().t, tipOn: 0}; }
  maskView(d) { return this.sten ? {...this.inMask(d), mkT: this.sten.show && !this.st && this.mask(d) ? 1 : 0} : {mk: this.blank().t, mkOn: 0, mkT: 0}; }
  view(target, w, h, bg, ground) {
    const MV = new Map(); if (this.scene) for (const p of this.live()) if (!MV.has(p.doc)) MV.set(p.doc, this.maskView(p.doc));
    const gl = this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, target); gl.viewport(0, 0, w, h); gl.clearColor(...bg); gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); if (!this.scene) return; const m = this.mats(w, h);
    if (ground) { const b = this.scene.mesh.box; gl.depthMask(false); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.bindVertexArray(this.vao0); this.use('shadow', {vp: m.vp, b: [(b.lo[0] + b.hi[0]) / 2, (b.lo[2] + b.hi[2]) / 2, (b.hi[0] - b.lo[0]) * .95, (b.hi[2] - b.lo[2]) * .62], k: .42}); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.depthMask(true); }
    const g = this.ring && !this.ring.flat ? this.ring : null; gl.disable(gl.CULL_FACE); gl.disable(gl.BLEND); gl.enable(gl.SAMPLE_ALPHA_TO_COVERAGE);
    const L = this.live(); for (const p of [...L.filter(p => !p.glow), ...L.filter(p => p.glow)]) { if (p.glow) { gl.disable(gl.SAMPLE_ALPHA_TO_COVERAGE); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); } this.use('show', {vp: m.vp, eye: m.eye, map: this.picture(p.doc).t, cut: p.glow ? 2 : p.cut ? (p.kind === 'body' ? 1.25 : 1) : 0, flatL: this.fullLight ? 1 : 0, ...this.fxOf(p), ring: g && g.doc === p.doc ? [...g.p, g.r] : [0, 0, 0, 0], sym: this.sym ? 1 : 0, ...this.tipView(g && g.doc === p.doc ? g : null), ...MV.get(p.doc), ...this.selView(p.doc)}); if (p.back) { gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(-2, -64); } this.draw([p]); gl.disable(gl.POLYGON_OFFSET_FILL); }
    gl.depthMask(true); gl.disable(gl.BLEND); gl.disable(gl.SAMPLE_ALPHA_TO_COVERAGE);
  }
  // small picture of the current scene (smooth edges), as RGBA pixels
  shot(w, h, bg) {
    const gl = this.gl; if (!this.sb || this.sb.w !== w || this.sb.h !== h) {
      const f = gl.createFramebuffer(), c = gl.createRenderbuffer(), z = gl.createRenderbuffer(), n = Math.min(8, gl.getParameter(gl.MAX_SAMPLES)); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.bindRenderbuffer(gl.RENDERBUFFER, c); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, n, gl.RGBA8, w, h); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, c);
      gl.bindRenderbuffer(gl.RENDERBUFFER, z); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, n, gl.DEPTH_COMPONENT24, w, h); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, z); this.sb = {f, w, h, o: this.tex(w, h)};
    }
    this.view(this.sb.f, w, h, bg, false); gl.bindFramebuffer(gl.READ_FRAMEBUFFER, this.sb.f); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, this.sb.o.f); gl.blitFramebuffer(0, 0, w, h, 0, 0, w, h, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    const p = this.read(this.sb.o), o = new Uint8ClampedArray(p.length); for (let y = 0; y < h; y++) o.set(p.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4); return o;
  }
}
