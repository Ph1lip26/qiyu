"""Session-scoped, memory-only prefill snapshots for Qwen hybrid attention."""
import copy, ctypes, time

def pressure():
    try:
        value=ctypes.c_int()
        size=ctypes.c_size_t(ctypes.sizeof(value))
        rc=ctypes.CDLL(None).sysctlbyname(b'kern.memorystatus_vm_pressure_level',
            ctypes.byref(value),ctypes.byref(size),None,0)
        return 0 if rc else value.value
    except (AttributeError,OSError):
        return 0

class Prefix:
    def __init__(self):
        self.pool=[]
        self.reason='首次输入'
        self.owner=None
        self.clear()
    def clear(self):
        self.pool.clear()
        self.ids=()
        self.layers=None
        self.saved=0
    def select(self,owner):
        if not owner:
            self.clear()
        elif self.owner!=owner:
            self.reason='会话或模式变化'
            if self.owner and self.owner[1:]!=owner[1:]:
                self.clear()
            elif self.layers is not None:
                self.pool.append((self.owner,self.ids,self.layers,self.saved))
                self.layers=None
                self.ids=()
                self.trim()
        self.owner=owner
    def trim(self):
        size=sum(c.nbytes for c in (self.layers or []))
        kept=[]
        for item in reversed(self.pool):
            n=sum(c.nbytes for c in item[2])
            if len(kept)<3 and size+n<=768*1024**2:
                kept.append(item);size+=n
        self.pool=kept[::-1]
    def expire(self,seconds):
        old=len(self.pool)
        self.pool=[x for x in self.pool if time.monotonic()-x[3]<seconds]
        if self.pool and pressure()>=2:
            self.clear();self.reason='内存压力';return True
        if self.layers is not None and (time.monotonic()-self.saved>=seconds or pressure()>=2):
            self.clear()
            return True
        return old!=len(self.pool)
    def prepare(self,model,ids,enabled):
        import mlx.core as mx
        from mlx_lm.models.cache import make_prompt_cache
        from mlx_lm.generate import generation_stream
        # Never trim a recurrent state. Only consume a verified exact prefix.
        if not enabled or not self.owner or pressure()>=2:
            self.clear()
            self.reason='复核、无会话或内存限制'
            return ids,None,0
        if self.layers is not None:self.pool.append((self.owner,self.ids,self.layers,self.saved))
        self.layers=None;self.ids=()
        matches=[x for x in self.pool if x[0]==self.owner and len(x[1])<len(ids) and tuple(ids[:len(x[1])])==x[1]]
        n=0;cache=None
        if matches:
            item=max(matches,key=lambda x:len(x[1]))
            n=len(item[1]);cache=copy.deepcopy(item[2])
            self.reason='匹配最长快照'
        elif any(x[0]==self.owner for x in self.pool):self.reason='前缀变化'
        self.trim()
        # Leave closing template tokens and the final logits to stream_generate.
        stop=len(ids)-12
        if stop<24 or stop<=n:
            if n:
                self.save(ids,n,cache)
            return ids[n:],cache,n
        if cache is None:
            cache=make_prompt_cache(model)
        with mx.stream(generation_stream):
            for pos in range(n,stop,256):
                x=mx.array(ids[pos:min(pos+256,stop)],dtype=mx.uint32)
                model(x[None],cache=cache)
                mx.eval([c.state for c in cache])
                mx.clear_cache()
            self.save(ids,stop,cache)
        return ids[stop:],cache,n
    def save(self,ids,n,cache):
        if pressure()>=2 or sum(c.nbytes for c in cache)>768*1024**2:
            return
        self.layers=copy.deepcopy(cache)
        self.ids=tuple(ids[:n])
        self.pool=[x for x in self.pool if x[:2]!=(self.owner,self.ids)]
        self.saved=time.monotonic()
        self.trim()
