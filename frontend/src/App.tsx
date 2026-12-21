import { useEffect, useState, type FormEvent } from 'react'
import {
  LayoutDashboard, ShoppingCart, Package, Truck, Files, ClipboardList,
  Users, Wallet, BarChart3, Settings, LogOut, Eye, EyeOff, Moon, Sun,
  Menu, ShieldCheck, Store, LockKeyhole, ChevronRight
} from 'lucide-react'
import { roleName, type Role } from './roles'
import ProductsPage from './ProductsPage'

type Identity = { username: string; role: Role; shop: { id: number; name: string }; organization: { id: number; name: string } }
type AuthResponse = { user?: Identity; detail?: string }

const modules = [
  { name: 'Tableau de bord', icon: LayoutDashboard, active: true },
  { name: 'Point de vente', icon: ShoppingCart },
  { name: 'Produits & stock', icon: Package, active: true },
  { name: 'Approvisionnements', icon: Truck },
  { name: 'Devis & proformas', icon: Files },
  { name: 'Inventaires', icon: ClipboardList },
  { name: 'Clients', icon: Users },
  { name: 'Caisse', icon: Wallet },
  { name: 'Rapports', icon: BarChart3 },
  { name: 'Paramètres', icon: Settings },
]

function cookie(name: string) {
  const item = document.cookie.split('; ').find(part => part.startsWith(name + '='))
  return item ? decodeURIComponent(item.slice(name.length + 1)) : ''
}

async function api(path: string, options: RequestInit = {}) {
  return fetch('/api/' + path, { credentials: 'include', ...options })
}

function Brand({ small = false }: { small?: boolean }) {
  return <div className={small ? 'brand brand-small' : 'brand'}>
    <img src="/motorcycle.svg" alt="" className="brand-symbol" />
    <span>MSF <strong>MOTORS</strong></span>
  </div>
}

function Login({ onLogin }: { onLogin: (user: Identity) => void }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [visible, setVisible] = useState(false)
  const [working, setWorking] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError('')
    setWorking(true)
    try {
      const csrf = await api('auth/csrf/')
      if (!csrf.ok) throw new Error('Le serveur est indisponible.')
      const response = await api('auth/login/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': cookie('csrftoken') },
        body: JSON.stringify({ username, password })
      })
      const data: AuthResponse = await response.json()
      if (!response.ok || !data.user) throw new Error(data.detail || 'Connexion impossible.')
      onLogin(data.user)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Une erreur est survenue.')
    } finally {
      setWorking(false)
    }
  }

  return <main className="auth-page">
    <div className="auth-ambient auth-ambient-one" aria-hidden="true" />
    <div className="auth-ambient auth-ambient-two" aria-hidden="true" />
    <section className="login-card" aria-label="Connexion à MSF MOTORS">
      <div className="auth-brand"><Brand /></div>
      <div className="motorcycle-stage" aria-hidden="true">
        <div className="motorcycle-moving"><img src="/motorcycle.svg" alt="" /></div>
        <div className="road-glow" />
      </div>
      <div className="auth-copy">
        <p className="eyebrow">VOTRE ESPACE PROFESSIONNEL</p>
        <h1>Bienvenue sur <span>MSF MOTORS</span></h1>
        <p>Votre boutique, votre stock, vos ventes.</p>
      </div>
      <form className="login-form" onSubmit={submit}>
        <label htmlFor="username">Identifiant</label>
        <input id="username" autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} placeholder="Votre identifiant" required />
        <div className="password-label"><label htmlFor="password">Mot de passe</label><LockKeyhole size={15} aria-hidden="true" /></div>
        <div className="password-field">
          <input id="password" type={visible ? 'text' : 'password'} autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} placeholder="Votre mot de passe" required />
          <button type="button" aria-label={visible ? 'Masquer le mot de passe' : 'Afficher le mot de passe'} onClick={() => setVisible(!visible)}>
            {visible ? <EyeOff size={18} /> : <Eye size={18} />}
          </button>
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="primary-button" type="submit" disabled={working}>{working ? 'Connexion en cours…' : 'Se connecter'} <ChevronRight size={19} /></button>
      </form>
      <p className="login-footer">© MSF MOTORS · Gestion commerciale sécurisée</p>
    </section>
  </main>
}

function Dashboard({ user, onLogout, theme, setTheme }: { user: Identity; onLogout: () => void; theme: 'light' | 'dark'; setTheme: (theme: 'light' | 'dark') => void }) {
  const [menuOpen, setMenuOpen] = useState(false)
  const [page, setPage] = useState<'dashboard' | 'products'>('dashboard')
  const [stockSummary, setStockSummary] = useState<{ products: number; units: number } | null>(null)

  useEffect(() => {
    if (page !== 'dashboard') return
    let alive = true
    api('products/?shop_id=' + user.shop.id + '&page_size=1')
      .then(async res => res.ok ? await res.json() as {stats: {products: number; units: number}} : null)
      .then(data => { if (alive && data) setStockSummary(data.stats) })
      .catch(() => {})
    return () => { alive = false }
  }, [page, user.shop.id])

  const menu = <nav className="nav-list" aria-label="Navigation principale">
    {modules.map(({ name, icon: Icon, active }) => {
      const selected = page === (name === 'Produits & stock' ? 'products' : 'dashboard') && (name === 'Tableau de bord' || name === 'Produits & stock')
      return <button key={name} type="button" className={selected ? 'nav-item active' : 'nav-item'} disabled={!active} aria-current={selected ? 'page' : undefined} title={active ? name : name + ' — prochaine phase'} onClick={() => {
        setPage(name === 'Produits & stock' ? 'products' : 'dashboard')
        setMenuOpen(false)
      }}>
        <Icon size={19} /> <span>{name}</span> {!active && <span className="soon">Bientôt</span>}
      </button>
    })}
  </nav>
  return <div className="dashboard-shell">
    <aside className="sidebar">
      <Brand small />
      <div className="sidebar-section">MENU PRINCIPAL</div>
      {menu}
      <div className="sidebar-footer"><div className="shop-indicator"><Store size={17}/><span>Boutique {user.shop.name}</span></div></div>
    </aside>
    <div className="dashboard-main">
      <header className="topbar">
        <button className="mobile-menu icon-button" aria-label="Ouvrir le menu" onClick={() => setMenuOpen(!menuOpen)}><Menu size={22}/></button>
        <div className="topbar-title"><span>ESPACE DE TRAVAIL</span><h1>{page === 'products' ? 'Produits & stock' : 'Tableau de bord'}</h1></div>
        <div className="topbar-actions">
          <button className="icon-button" aria-label="Changer le thème" onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}>{theme === 'light' ? <Moon size={19}/> : <Sun size={19}/>}</button>
          <div className="account"><span className="avatar">{user.username.slice(0, 1).toUpperCase()}</span><div><strong>{user.username}</strong><small>{roleName(user.role)}</small></div></div>
          <button className="icon-button" aria-label="Se déconnecter" onClick={onLogout}><LogOut size={19}/></button>
        </div>
      </header>
      {menuOpen && <div className="mobile-nav">{menu}</div>}
      {page === 'products' ? <ProductsPage shopId={user.shop.id}/> : <main className="workspace">
        <div className="welcome-line"><div><p className="eyebrow">BIENVENUE DANS VOTRE BOUTIQUE</p><h2>Bonjour, {user.username} <span className="wave">✦</span></h2><p>Votre espace MSF MOTORS est prêt.</p></div><span className="shop-badge"><Store size={16}/> Boutique {user.shop.name}</span></div>
        <div className="metric-grid">
          {[
            {title:'Ventes du jour',icon:ShoppingCart,value:'—',note:'Disponible dans une prochaine phase'},
            {title:'Produits en stock',icon:Package,value:stockSummary ? stockSummary.units.toLocaleString('fr-FR') : '—',note:stockSummary ? stockSummary.products + ' références enregistrées' : 'Chargement du stock…'},
            {title:'Crédits clients',icon:Wallet,value:'—',note:'Disponible dans une prochaine phase'},
            {title:'Approvisionnements',icon:Truck,value:'—',note:'Disponible dans une prochaine phase'}
          ].map(({ title,icon:Icon,value,note }) =>
            <div className="metric-card" key={title}><div className="metric-heading"><span>{title}</span><Icon size={19}/></div><div className="metric-value">{value}</div><div className="metric-caption">{note}</div></div>)}
        </div>
        <div className="welcome-card"><div className="shield"><ShieldCheck size={24}/></div><div><h3>Votre catalogue est prêt</h3><p>Gérez les motos, pièces et accessoires depuis « Produits & stock ». Les approvisionnements et le POS viendront dans les prochaines phases.</p></div></div>
        <div className="upcoming"><h3>Modules prévus</h3><div className="upcoming-grid">{modules.filter(m=>!m.active).slice(0,6).map(({name,icon:Icon})=><div className="upcoming-item" key={name}><Icon size={18}/><span>{name}</span><small>À venir</small></div>)}</div></div>
      </main>}
    </div>
  </div>
}

export default function App() {
  const [user, setUser] = useState<Identity | null | undefined>(undefined)
  const [theme, setTheme] = useState<'light' | 'dark'>(() => localStorage.getItem('msf-theme') === 'dark' ? 'dark' : 'light')

  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem('msf-theme', theme) }, [theme])
  useEffect(() => {
    let mounted = true
    api('auth/me/').then(async response => {
      const data: AuthResponse = await response.json()
      if (mounted) setUser(response.ok && data.user ? data.user : null)
    }).catch(() => { if (mounted) setUser(null) })
    return () => { mounted = false }
  }, [])

  async function logout() {
    try {
      await api('auth/csrf/')
      const response = await api('auth/logout/', { method: 'POST', headers: { 'X-CSRFToken': cookie('csrftoken') } })
      if (!response.ok) throw new Error('Déconnexion impossible')
      setUser(null)
    } catch {
      window.alert('Impossible de se déconnecter pour le moment.')
    }
  }

  if (user === undefined) return <div className="loading-screen"><img src="/motorcycle.svg" alt="" /><span>Chargement de MSF MOTORS…</span></div>
  if (user === null) return <Login onLogin={setUser} />
  return <Dashboard user={user} onLogout={logout} theme={theme} setTheme={setTheme} />
}
