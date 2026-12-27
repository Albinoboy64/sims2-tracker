// Read by tools/undeclared.py: each script's names against what it, the other scripts and the browser declare. Node's own
// script reader (acorn) does the parsing; a script it can't read is listed as PARSE.
const acorn=require("internal/deps/acorn/acorn/dist/acorn"), fs=require("fs"), path=require("path"); const dir=process.argv[2];
const top=new Set(), res=[]; const names=p=>{ if(!p) return []; switch(p.type){case"Identifier":return [p.name];case"ObjectPattern":return p.properties.flatMap(x=>names(x.type==="RestElement"?x.argument:x.value));case"ArrayPattern":return p.elements.flatMap(names);case"AssignmentPattern":return names(p.left);case"RestElement":return names(p.argument);} return []; };
const files=fs.readdirSync(dir);
for (const f of files){ const src=fs.readFileSync(path.join(dir,f),"utf8"); let ast; try{ ast=acorn.parse(src,{ecmaVersion:"latest",sourceType:"script",locations:true,allowAwaitOutsideFunction:true,allowReturnOutsideFunction:true}); }catch(e){ try{ ast=acorn.parse(src,{ecmaVersion:"latest",sourceType:"module",locations:true}); }catch(e2){ console.log("PARSE",f,e.message); continue; } }
 const hoist=(n,s,fn)=>{ if(!n||typeof n!=="object")return; if(Array.isArray(n)){n.forEach(x=>hoist(x,s,fn));return;} if(n.type==="VariableDeclaration"&&n.kind==="var"){n.declarations.forEach(d=>names(d.id).forEach(x=>s.add(x)));} if(/Function/.test(n.type)||n.type==="ArrowFunctionExpression")return; for(const k in n) if(k!=="loc"&&k!=="type") if(n[k]&&typeof n[k]==="object") hoist(n[k],s,fn); };
 const decl=(body,s)=>{ for(const n of body){ if(n.type==="VariableDeclaration") n.declarations.forEach(d=>names(d.id).forEach(x=>s.add(x))); if((n.type==="FunctionDeclaration"||n.type==="ClassDeclaration")&&n.id) s.add(n.id.name); if(n.type==="ImportDeclaration") n.specifiers.forEach(x=>s.add(x.local.name)); if(/^Export/.test(n.type)&&n.declaration) decl([n.declaration],s);} };
 const walk=(n,sc)=>{ if(!n||typeof n!=="object")return; if(Array.isArray(n)){n.forEach(x=>walk(x,sc));return;} switch(n.type){
  case"Identifier": if(!sc.some(s=>s.has(n.name))) res.push([f,n.loc.start.line,n.name]); return;
  case"MemberExpression": walk(n.object,sc); if(n.computed) walk(n.property,sc); return;
  case"Property": if(n.computed) walk(n.key,sc); walk(n.value,sc); return;
  case"MethodDefinition":case"PropertyDefinition": if(n.computed) walk(n.key,sc); walk(n.value,sc); return;
  case"LabeledStatement": walk(n.body,sc); return; case"BreakStatement":case"ContinueStatement":case"MetaProperty": return;
  case"FunctionDeclaration":case"FunctionExpression":case"ArrowFunctionExpression":{ const s=new Set(["arguments"]); if(n.id&&n.type==="FunctionExpression") s.add(n.id.name); n.params.forEach(p=>names(p).forEach(x=>s.add(x))); hoist(n.body,s); const s2=[...sc,s]; n.params.forEach(p=>walk(p,s2)); walk(n.body,s2); return; }
  case"BlockStatement":case"StaticBlock":{ const s=new Set(); decl(n.body,s); walk(n.body,[...sc,s]); return; }
  case"SwitchStatement":{ const s=new Set(); n.cases.forEach(c=>decl(c.consequent,s)); walk(n.discriminant,sc); n.cases.forEach(c=>{walk(c.test,[...sc,s]);walk(c.consequent,[...sc,s]);}); return; }
  case"ForStatement":case"ForInStatement":case"ForOfStatement":{ const s=new Set(); const i=n.init||n.left; if(i?.type==="VariableDeclaration") decl([i],s); const q=[...sc,s]; for(const k of ["init","left","test","update","right","body"]) walk(n[k],q); return; }
  case"CatchClause":{ const s=new Set(names(n.param)); walk(n.param,[...sc,s]); walk(n.body,[...sc,s]); return; }
  case"ClassExpression":case"ClassDeclaration":{ walk(n.superClass,sc); walk(n.body,[...sc,new Set(n.id?[n.id.name]:[])]); return; }
  case"UnaryExpression": if(n.operator==="typeof"&&n.argument.type==="Identifier") return; }
  for(const k in n) if(k!=="loc"&&k!=="type"&&n[k]&&typeof n[k]==="object") walk(n[k],sc); };
 const g=new Set(); decl(ast.body,g); hoist(ast.body,g); g.forEach(x=>top.add(x)); for (const m of src.matchAll(/(?:window|self|globalThis)\.([A-Za-z_$][\w$]*)\s*(?:=|\|\|=)[^=]/g)) top.add(m[1]);
 walk(ast.body,[g]); }
const by={}; for(const [f,l,n] of res) if(!top.has(n)) (by[n]||=[]).push(f+":"+l); for(const n of Object.keys(by).sort()) if(!(n in globalThis)) console.log(n,by[n].length,by[n].slice(0,3).join(" "));
