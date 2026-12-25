import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
export const metadata: Metadata = { title: "Urdu Transcription Software", description: "Local Urdu & Urdu-English Speech Recognition Prototype" };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>
    <header className="site-header"><div className="shell header-inner">
      <Link href="/" className="brand"><span className="brand-mark" lang="ur">ا</span><span>Urdu Transcription Software<small>Local Urdu &amp; Urdu-English Speech Recognition Prototype</small></span></Link>
      <nav aria-label="Main navigation"><Link href="/">Recordings</Link><Link href="/evaluation">Evaluation</Link><Link className="button primary" href="/jobs/new">New Transcription</Link></nav>
    </div></header>
    <main className="shell">{children}</main>
    <footer className="shell footer"><span>Recordings and transcripts are stored locally on this machine.</span><span>Powered by Faster-Whisper · Prototype 01</span></footer>
  </body></html>;
}
