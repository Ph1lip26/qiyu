import Cocoa
import WebKit
import PDFKit
import Darwin

let support = FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0].appendingPathComponent("QiyuLocal")
let q = support.appendingPathComponent("runtime").resolvingSymlinksInPath()
let test = CommandLine.arguments.contains("--ui-test")
let assets = Bundle.main.resourceURL!
let tempRoot = ProcessInfo.processInfo.environment["TMPDIR"].map { URL(fileURLWithPath:$0, isDirectory:true) } ?? FileManager.default.temporaryDirectory
let base = test ? tempRoot.appendingPathComponent("QiyuTest") : support
let store = base.appendingPathComponent("history.json")
typealias Obj = [String:Any]
func encoded(_ x:Any)->Data { (try? JSONSerialization.data(withJSONObject:x,options:[.fragmentsAllowed])) ?? Data() }
class Host:NSObject,NSApplicationDelegate,NSWindowDelegate,WKScriptMessageHandler,WKUIDelegate,WKNavigationDelegate {
 var win:NSWindow!
 var web:WKWebView!
 var proc:Process?
 var writer:FileHandle?
 var locked=false
 var busy=false
 var mode=0
 var token=0
 func send(_ data:Obj){
  let str=String(decoding:encoded(data),as:UTF8.self)
  web.evaluateJavaScript("window.receive("+str+")",completionHandler:nil)
 }
 func stop(){
  token+=1
  let old=proc
  proc=nil; writer=nil; busy=false
  if let p=old,p.isRunning { p.terminate()
   DispatchQueue.main.asyncAfter(deadline:.now()+1.5){ if p.isRunning {kill(p.processIdentifier,SIGKILL)} }
  }
 }
 func launch(_ port:Int) throws {
  let p=Process(), ip=Pipe(),op=Pipe()
  p.executableURL=q.appendingPathComponent("venv/bin/python")
  p.arguments=["-Bu",assets.appendingPathComponent("worker.py").path]
  p.currentDirectoryURL=q
  p.environment=["PATH":"/usr/bin:/bin:/usr/sbin:/sbin","HOME":q.path+"/home","TMPDIR":q.path+"/tmp/","HF_HOME":q.path+"/hf","HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","Q_RUNTIME":q.path,"HF_HUB_DISABLE_TELEMETRY":"1","TOKENIZERS_PARALLELISM":"false","LANG":"en_US.UTF-8","PYTHONUTF8":"1"]
  p.standardInput=ip;p.standardOutput=op;p.standardError=FileHandle.nullDevice
  try p.run()
  proc=p;writer=ip.fileHandleForWriting;mode=port;token+=1
  let gen=token, handle=op.fileHandleForReading
  DispatchQueue.global(qos:.userInitiated).async {
   var buf=Data()
   while true {
    let d=handle.availableData
    if d.isEmpty {break}
    buf.append(d)
    while let idx=buf.firstIndex(of:10) {
     let line=buf.prefix(upTo:idx)
     if let event=try? JSONSerialization.jsonObject(with:line) as? Obj {
      DispatchQueue.main.async {
       guard self.token==gen else{return}
       let kind=event["event"] as? String ?? ""
       if ["done","models","error"].contains(kind){self.busy=false}
       self.send(event)
       if kind=="error" || kind=="idle" || (port != 0 && ["done","models"].contains(kind)){ self.stop() }
      }
     }
     buf.removeSubrange(...idx)
    }
   }
   DispatchQueue.main.async {
    if self.token==gen{
     let b=self.busy;self.stop()
     self.send(["event":b ? "error":"idle","text":"本机推理进程已退出。请重试或检查可用内存。"])
    }
   }
  }
 }
 func userContentController(_ u:WKUserContentController,didReceive msg:WKScriptMessage){
  guard msg.frameInfo.isMainFrame,let data=msg.body as? Obj,let action=data["op"] as? String else{return}
  if test {print("action",action)}
  switch action{
  case "init":
   do {
    try FileManager.default.createDirectory(at:base,withIntermediateDirectories:true,attributes:[.posixPermissions:0o700])
    var state:Obj=[:]
    if FileManager.default.fileExists(atPath:store.path){
     guard let obj=try JSONSerialization.jsonObject(with:Data(contentsOf:store)) as? Obj,obj["chats"] is [Obj] else{throw CocoaError(.fileReadCorruptFile)}
     state=obj
    }
    let builtins = ["Qwen3.5-4B-4bit","Qwen3.5-4B-6bit","gemma-4-e4b-it-4bit"].filter {
     FileManager.default.fileExists(atPath:q.appendingPathComponent("models/\($0)/verified.local").path)
    }
    send(["event":"init","state":state,"test":test,"builtins":builtins])
   }catch{locked=true;send(["event":"locked"])}
  case "save":
   if !locked, let obj=data["state"] as? Obj {
    do{try encoded(obj).write(to:store,options:.atomic)}catch{send(["event":"saveError"])}
   }
  case "copy":
   if let s=data["text"] as? String {NSPasteboard.general.clearContents(); NSPasteboard.general.setString(s,forType:.string)}
  case "drag":if let e=NSApp.currentEvent,e.type == .leftMouseDown {win.performDrag(with:e)}
  case "stop": stop();send(["event":"idle"])
  case "pdf","docx":
   guard let raw=data["bytes"] as? String,let file=Data(base64Encoded:raw) else{return}
   var body=""
   if action=="pdf",let pdf=PDFDocument(data:file){
    for i in 0..<min(100,pdf.pageCount){body+=(pdf.page(at:i)?.string ?? "")+"\n"; if body.count>14000{break}}
   }else if action=="docx"{body=(try? NSAttributedString(data:file,options:[.documentType:NSAttributedString.DocumentType.officeOpenXML],documentAttributes:nil).string) ?? ""}
   send(["event":"document","name":data["name"] ?? "文档","text":String(body.prefix(14001))])
  case "ask","list","timer":
   if action=="timer" && (proc==nil || busy){return}
   if busy{return}
   let port=data["port"] as? Int ?? 0
   if mode != port || proc?.isRunning != true {stop()}
   do{
    if proc==nil{try launch(port)}
    busy=action != "timer"
    let packet=encoded(data)+Data([10])
    guard let file=writer else{return}
    DispatchQueue.global().async {
     do{try file.write(contentsOf:packet)}catch{
      DispatchQueue.main.async{if self.writer === file {self.stop();self.send(["event":"error","text":"本机连接中断，请重新发送。"])}}
     }
    }
   }catch{stop();send(["event":"error","text":"未找到运行环境。请先运行随附的「安装运行环境.command」。"])}
  case "test": if test {try? encoded(data).write(to:base.appendingPathComponent("test.json"));NSApp.terminate(nil)}
  default:break
  }
 }
 func webView(_ webView:WKWebView,runOpenPanelWith parameters:WKOpenPanelParameters,initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping ([URL]?)->Void){
  let panel=NSOpenPanel();panel.allowsMultipleSelection=false
  panel.beginSheetModal(for:win){v in completionHandler(v == .OK ? panel.urls:nil)}
 }
 func webView(_ w:WKWebView,decidePolicyFor action:WKNavigationAction,decisionHandler:@escaping (WKNavigationActionPolicy)->Void){
  if test {print("navigate", action.request.url as Any)}
  decisionHandler(action.request.url?.standardizedFileURL.path==assets.appendingPathComponent("index.html").standardizedFileURL.path ? .allow:.cancel)
 }
 func applicationDidFinishLaunching(_ n:Notification){
  setbuf(stdout,nil); if test {print("boot",assets)}
  signal(SIGPIPE,SIG_IGN);umask(0o077)
  let bar=NSMenu()
  func menu(_ name:String,_ items:[(String,String,String)]){
   let i=NSMenuItem();bar.addItem(i);let m=NSMenu(title:name);i.submenu=m
   for (title,a,k) in items{
    let item=m.addItem(withTitle:title,action:NSSelectorFromString(a),keyEquivalent:k)
    if a=="newChat:" || a=="prefs:" {item.target=self}
   }
  }
  menu("栖语",[("设置…","prefs:",","),("隐藏栖语","hide:","h"),("退出栖语","terminate:","q")])
  menu("文件",[("新对话","newChat:","n"),("关闭窗口","performClose:","w")])
  menu("编辑",[("撤销","undo:","z"),("重做","redo:","Z"),("剪切","cut:","x"),("复制","copy:","c"),("粘贴","paste:","v"),("全选","selectAll:","a")])
  menu("窗口",[("最小化","performMiniaturize:","m"),("缩放","performZoom:","")])
  NSApp.mainMenu=bar
  let cfg=WKWebViewConfiguration()
  if test {
   cfg.userContentController.addUserScript(WKUserScript(source:"window.onerror=function(m,s,l){window.webkit.messageHandlers.native.postMessage({op:'JS '+m+' '+l})}",injectionTime:.atDocumentStart,forMainFrameOnly:true))
  }
  cfg.websiteDataStore = .nonPersistent()
  cfg.userContentController.add(self,name:"native")
  web=WKWebView(frame:.zero,configuration:cfg);web.uiDelegate=self;web.navigationDelegate=self
  win=NSWindow(contentRect:NSRect(x:0,y:0,width:1110,height:760),styleMask:[.titled,.closable,.miniaturizable,.resizable,.fullSizeContentView],backing:.buffered,defer:false)
  win.title="栖语";win.titlebarAppearsTransparent=true;win.titleVisibility = .hidden;win.isReleasedWhenClosed=false
  win.contentMinSize=NSSize(width:760,height:540)
  win.delegate=self;win.contentView=web;win.center()
  if !test {win.setFrameAutosaveName("QiyuWindow");win.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)}
  if test {DispatchQueue.main.asyncAfter(deadline:.now()+4){ self.web.evaluateJavaScript("document.title+' '+typeof window.receive+' '+document.body.innerText.slice(0,80)"){a,e in print(a as Any,e as Any)} }}
  web.loadFileURL(assets.appendingPathComponent("index.html"),allowingReadAccessTo:assets)
 }
 @objc func newChat(){send(["event":"new"])}
 @objc func prefs(){send(["event":"settings"])}
 func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool{true}
 func applicationWillTerminate(_ notification:Notification){stop()}
 func webViewWebContentProcessDidTerminate(_ webView:WKWebView){stop();webView.reload()}
}
let app=NSApplication.shared
let host=Host()
app.setActivationPolicy(test ? .prohibited:.regular)
app.delegate=host
app.run()
