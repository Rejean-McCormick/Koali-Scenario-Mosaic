// No network requests. Changes presentation only.
export function initWorldDetail(root){
  if(root.dataset.kwInitialized==='true')return;
  root.dataset.kwInitialized='true';
  const select=(scope,buttonAttr,panelAttr,value)=>{
    for(const b of scope.querySelectorAll('button['+buttonAttr+']'))b.setAttribute('aria-pressed',String(b.getAttribute(buttonAttr)===value));
    for(const p of scope.querySelectorAll('['+panelAttr+']'))p.hidden=p.getAttribute(panelAttr)!==value;
  };
  root.addEventListener('click',event=>{
    const b=event.target instanceof Element?event.target.closest('button'):null;
    if(!b||!root.contains(b))return;
    if(b.hasAttribute('data-kw-stage'))select(root,'data-kw-stage','data-kw-stage-panel',b.dataset.kwStage);
    else if(b.hasAttribute('data-kw-path'))select(root,'data-kw-path','data-kw-path-panel',b.dataset.kwPath);
    else if(b.hasAttribute('data-kw-node')){
      const scope=b.closest('[data-kw-path-panel]');
      if(scope)select(scope,'data-kw-node','data-kw-node-panel',b.dataset.kwNode);
    }
  });
  root.addEventListener('keydown',event=>{
    const b=event.target instanceof Element?event.target.closest('button'):null;
    if(!b||!['ArrowRight','ArrowLeft','ArrowDown','ArrowUp','Home','End'].includes(event.key))return;
    const attr=['data-kw-stage','data-kw-path','data-kw-node'].find(a=>b.hasAttribute(a));
    if(!attr)return;
    const group=attr==='data-kw-node'?b.closest('[data-kw-path-panel]'):root;
    if(!group)return;
    const buttons=[...group.querySelectorAll('button['+attr+']')];
    const at=buttons.indexOf(b);if(at<0)return;
    event.preventDefault();
    const next=event.key==='Home'?0:event.key==='End'?buttons.length-1:(at+(['ArrowRight','ArrowDown'].includes(event.key)?1:-1)+buttons.length)%buttons.length;
    buttons[next].focus();buttons[next].click();
  });
  const checkpoint=new URLSearchParams(location.search).get('checkpoint');
  if(checkpoint&&/^T[0-5]$/.test(checkpoint)){
    const b=root.querySelector('button[data-kw-stage="'+checkpoint+'"]');if(b)b.click();
  }
}
function start(){document.querySelectorAll('[data-kw-detail]').forEach(initWorldDetail);}
if(typeof document!=='undefined'){
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start,{once:true});else start();
}
