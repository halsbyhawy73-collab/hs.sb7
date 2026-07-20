import React from 'react';

function CommandRow({ cmd, arg, desc, accent = "primary" }: { cmd: string; arg?: string; desc: string, accent?: "cyan" | "amber" | "fuchsia" }) {
  const accentColors = {
    cyan: "text-cyan-300 bg-cyan-950/40 border-cyan-800/50",
    amber: "text-amber-300 bg-amber-950/40 border-amber-800/50",
    fuchsia: "text-fuchsia-300 bg-fuchsia-950/40 border-fuchsia-800/50",
  };

  return (
    <div className="flex flex-col gap-2 pb-4 border-b border-border/30 last:border-0 last:pb-0 hover:bg-white/[0.02] p-2 -mx-2 rounded-lg transition-colors">
      <div className="flex items-center flex-wrap gap-2">
        <code className="px-2.5 py-1 rounded-md bg-white/10 text-white font-mono text-sm font-semibold shadow-sm border border-white/5">
          {cmd}
        </code>
        {arg && (
          <code className={`px-2 py-1 rounded-md font-mono text-xs font-medium border ${accentColors[accent]}`}>
            {arg}
          </code>
        )}
      </div>
      <p className="text-sm text-muted-foreground/90 font-medium pr-1">{desc}</p>
    </div>
  );
}

export default function App() {
  return (
    <div 
      className="min-h-screen w-full bg-background text-foreground font-sans relative overflow-x-hidden selection:bg-primary/30"
      dir="rtl"
    >
      {/* Background Ambience */}
      <div 
        className="fixed inset-0 pointer-events-none opacity-50 z-0"
        style={{
          background: 'radial-gradient(circle at 50% -10%, hsl(var(--primary) / 0.15) 0%, transparent 60%)'
        }}
      />
      <div className="fixed inset-0 pointer-events-none opacity-20 z-0 bg-[url('data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI4IiBoZWlnaHQ9IjgiPgo8cmVjdCB3aWR0aD0iOCIgaGVpZ2h0PSI4IiBmaWxsPSIjZmZmIiBmaWxsLW9wYWNpdHk9IjAuMDIiLz4KPC9zdmc+')] [mask-image:linear-gradient(to_bottom,white_0%,transparent_100%)] mix-blend-overlay" />

      <div className="relative z-10 max-w-5xl mx-auto p-6 md:p-12 space-y-12">
        
        {/* Header Section */}
        <header className="flex flex-col md:flex-row md:items-end justify-between gap-6 border-b border-border/50 pb-8">
          <div className="space-y-3">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/5 border border-white/10 text-xs font-mono text-muted-foreground mb-2 shadow-sm">
              <span>رقم الغرفة:</span>
              <span className="text-primary font-semibold tracking-wider opacity-90 text-[11px]">69f4a6fa0ff69986e72c33ec</span>
            </div>
            <h1 className="text-4xl md:text-5xl font-bold tracking-tight text-white/95">
              High Rise Welcome Bot
            </h1>
            <p className="text-muted-foreground/80 font-medium text-lg">
              لوحة التحكم المركزية وأوامر التشغيل
            </p>
          </div>

          <div className="flex items-center gap-3 bg-black/40 border border-white/5 px-6 py-3 rounded-2xl shadow-xl backdrop-blur-sm self-start md:self-auto">
            <span className="font-bold text-emerald-400 tracking-wide text-sm">🟢 متصل</span>
          </div>
        </header>

        {/* Commands Grid */}
        <main className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 md:gap-8 items-start">
          
          {/* Public Commands */}
          <section className="bg-card border-t-4 border-t-cyan-500 border-x border-b border-border/50 rounded-2xl shadow-2xl overflow-hidden flex flex-col relative group hover:border-border/80 transition-colors">
            <div className="absolute inset-0 bg-gradient-to-b from-cyan-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none" />
            <div className="px-6 py-5 border-b border-border/50 bg-black/20 backdrop-blur-sm">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center text-cyan-400">
                  <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M17 6.1H3"/><path d="M21 12.1H3"/><path d="M15.1 18H3"/></svg>
                </div>
                <div>
                  <h2 className="text-xl font-bold text-white/95">أوامر المحادثة</h2>
                  <p className="text-xs text-cyan-400/80 mt-0.5 font-medium">متاحة للجميع (للجميع)</p>
                </div>
              </div>
            </div>
            <div className="p-6 flex-1 space-y-2">
              <CommandRow cmd="فوك" desc="يرفعك للطابق الثالث" accent="cyan" />
              <CommandRow cmd="نزلني" desc="يعيدك للمدخل" accent="cyan" />
              <CommandRow cmd="موقعي" desc="يُرسل موقعك همساً" accent="cyan" />
            </div>
          </section>

          {/* Admin Commands */}
          <section className="bg-card border-t-4 border-t-amber-500 border-x border-b border-border/50 rounded-2xl shadow-2xl overflow-hidden flex flex-col relative group hover:border-border/80 transition-colors">
            <div className="absolute inset-0 bg-gradient-to-b from-amber-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none" />
            <div className="px-6 py-5 border-b border-border/50 bg-black/20 backdrop-blur-sm">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400">
                  <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/><path d="m9 12 2 2 4-4"/></svg>
                </div>
                <div>
                  <h2 className="text-xl font-bold text-white/95">أوامر المشرفين</h2>
                  <p className="text-xs text-amber-400/80 mt-0.5 font-medium">متاحة في المحادثة (للمشرفين فقط)</p>
                </div>
              </div>
            </div>
            <div className="p-6 flex-1 space-y-2">
              <CommandRow cmd="جيب" arg="[اسم]" desc="ينقل اللاعب إليك" accent="amber" />
              <CommandRow cmd="وديني" arg="[اسم]" desc="ينقلك إلى اللاعب" accent="amber" />
              <CommandRow cmd="طرد" arg="[اسم]" desc="يطرد اللاعب من الغرفة" accent="amber" />
              <CommandRow cmd="كتم" arg="[اسم]" desc="يكتم اللاعب لمدة 5 دقائق" accent="amber" />
            </div>
          </section>

          {/* Private Commands */}
          <section className="bg-card border-t-4 border-t-fuchsia-500 border-x border-b border-border/50 rounded-2xl shadow-2xl overflow-hidden flex flex-col md:col-span-2 lg:col-span-1 relative group hover:border-border/80 transition-colors">
            <div className="absolute inset-0 bg-gradient-to-b from-fuchsia-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none" />
            <div className="px-6 py-5 border-b border-border/50 bg-black/20 backdrop-blur-sm">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-fuchsia-500/10 border border-fuchsia-500/20 flex items-center justify-center text-fuchsia-400">
                  <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
                </div>
                <div>
                  <h2 className="text-xl font-bold text-white/95">أوامر الإدارة الخاصة</h2>
                  <p className="text-xs text-fuchsia-400/80 mt-0.5 font-medium">رسائل خاصة للبوت (خاص المالك فقط)</p>
                </div>
              </div>
            </div>
            <div className="p-6 flex-1 space-y-2">
              <CommandRow cmd="/اضافة" arg="[عبارة]" desc="يضيف عبارة ترحيب عشوائية جديدة" accent="fuchsia" />
              <CommandRow cmd="/عبارات" desc="يعرض قائمة بكل عبارات الترحيب" accent="fuchsia" />
              <CommandRow cmd="/حذف عبارة" arg="رقم:N" desc="يحذف عبارة معينة باستخدام رقمها" accent="fuchsia" />
              <CommandRow cmd="[اسم]:" arg="[نص]" desc="يُرسل ترحيب خاص لشخص معين عند دخوله" accent="fuchsia" />
              <CommandRow cmd="يمين / يسار / أمام / خلف" desc="تحريك البوت خطوة واحدة في الاتجاه المحدد" accent="fuchsia" />
              <CommandRow cmd="طابق3:" arg="x y z" desc="تعيين وتحديث إحداثيات موقع الطابق الثالث" accent="fuchsia" />
            </div>
          </section>

        </main>
      </div>
    </div>
  );
}
