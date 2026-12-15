import { useEffect, useState } from "react";
import WorkforcePage from "./apps/workforce/WorkforcePage";
import { resolveRoute, sectionFor } from "./apps/workforce/routes";

const prefix = import.meta.env.BASE_URL.slice(0,-1);
function currentPath() {
  const route=resolveRoute(location.pathname.slice(prefix.length),location.hash);
  if(route.replace) history.replaceState(null,"",prefix+route.path+location.search);
  return route.path;
}
export default function Non1App() {
  const [path,setPath]=useState(currentPath);
  useEffect(()=>{
    document.title="No.N+1";
    const changed=()=>setPath(currentPath());
    window.addEventListener("popstate",changed);
    window.addEventListener("hashchange",changed);
    return ()=>{window.removeEventListener("popstate",changed);window.removeEventListener("hashchange",changed);};
  },[]);
  function navigate(path:string) {if(prefix+path===location.pathname)return;history.pushState(null,"",prefix+path);setPath(path);}
  return <WorkforcePage sub={sectionFor(path)?.id||"not-found"} navigate={navigate}/>;
}
