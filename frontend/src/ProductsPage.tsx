import { useEffect, useState, type FormEvent } from 'react'
import {
  Package, Cog, ShieldCheck, Plus, Search, AlertTriangle, Boxes, PackageX,
  Pencil, X, ChevronLeft, ChevronRight, Filter, ClipboardList, Check,
  ArrowUpRight, Clock3, Store
} from 'lucide-react'
import { formatFCFA, categoryName, type Category } from './productUtils'
import './products.css'

export type Product = {
  id: number
  shop_id: number
  category: Category
  name: string
  brand: string
  model_name: string
  compatible_models: string
  variant: string
  sku: string
  unit: string
  purchase_price: number
  sale_price: number
  stock: number
  minimum_stock: number
  track_chassis: boolean
  is_active: boolean
  created_at: string
}

type Summary = { products: number; units: number; low_stock: number; out_of_stock: number }
type ListResponse = {
  results: Product[]
  total: number
  page: number
  pages: number
  stats: Summary
  can_edit: boolean
  shop: { id: number; name: string }
}
type Detail = {
  product: Product
  chassis: { number: string; status: string }[]
  movements: { kind: string; quantity_delta: number; quantity_after: number; date: string; user: string }[]
}
type FormState = {
  category: Category
  name: string
  brand: string
  model_name: string
  compatible_models: string
  variant: string
  sku: string
  unit: string
  purchase_price: string
  sale_price: string
  minimum_stock: string
  opening_quantity: string
  track_chassis: boolean
  chassis_text: string
}

const brands = ['Jakarta', 'Haojue', 'Sanya', 'Apsonic', 'TVS']
const models: Record<string, string[]> = {
  Jakarta: ['110', '110-3', '110A', '125', 'X1'],
  Haojue: ['HJ110', 'HJ125', 'DK125'],
  Sanya: ['110', '125', 'SY150'],
  Apsonic: ['AP110', 'AP125', 'AP150'],
  TVS: ['HLX 125', 'HLX 150', 'Neo'],
}
const units = [
  ['PCS', 'Pièce (PCS)'], ['BOITE', 'Boîte'], ['CARTON', 'Carton'],
  ['PAQUET', 'Paquet'], ['METRE', 'Mètre'], ['LITRE', 'Litre'],
]

const newForm = (category: Category = 'MOTO'): FormState => ({
  category, name: '', brand: '', model_name: '', compatible_models: '',
  variant: '', sku: '', unit: 'PCS', purchase_price: '', sale_price: '',
  minimum_stock: '3', opening_quantity: '0', track_chassis: false, chassis_text: '',
})
function editForm(p: Product): FormState {
  return {
    ...newForm(p.category),
    name: p.name,
    brand: p.brand,
    model_name: p.model_name,
    compatible_models: p.compatible_models,
    variant: p.variant,
    sku: p.sku,
    unit: p.unit,
    purchase_price: String(p.purchase_price),
    sale_price: String(p.sale_price),
    minimum_stock: String(p.minimum_stock),
    opening_quantity: String(p.stock),
    track_chassis: p.track_chassis,
  }
}
function csrfCookie() {
  const match = document.cookie.split('; ').find(item => item.startsWith('csrftoken='))
  return match ? decodeURIComponent(match.slice('csrftoken='.length)) : ''
}
async function requestJSON<T>(path: string, options: RequestInit = {}): Promise<T> {
  const isWrite = Boolean(options.method && options.method !== 'GET')
  if (isWrite) {
    const csrf = await fetch('/api/auth/csrf/', { credentials: 'include' })
    if (!csrf.ok) throw new Error('Session indisponible. Reconnectez-vous.')
  }
  const headers = new Headers(options.headers)
  if (isWrite) {
    headers.set('Content-Type', 'application/json')
    headers.set('X-CSRFToken', csrfCookie())
  }
  const response = await fetch('/api/products/' + path, { credentials: 'include', ...options, headers })
  const data = await response.json().catch(() => ({})) as T & { detail?: string }
  if (!response.ok) throw new Error(data.detail || 'Une erreur est survenue.')
  return data
}
function CategoryArt({ category }: { category: Category }) {
  return <span className={'catalog-art art-' + category.toLowerCase()}>
    {category === 'MOTO'
      ? <img src="/motorcycle.svg" alt="" />
      : category === 'PIECE'
        ? <Cog size={25} strokeWidth={1.8} />
        : <ShieldCheck size={25} strokeWidth={1.8} />}
  </span>
}
function StockBadge({ product }: { product: Product }) {
  if (product.stock === 0) return <span className="stock-pill stock-empty">Rupture</span>
  if (product.stock <= product.minimum_stock) return <span className="stock-pill stock-low">Stock faible</span>
  return <span className="stock-pill stock-good">Disponible</span>
}

export default function ProductsPage({ shopId }: { shopId: number }) {
  const [records, setRecords] = useState<Product[]>([])
  const [stats, setStats] = useState<Summary>({ products: 0, units: 0, low_stock: 0, out_of_stock: 0 })
  const [canEdit, setCanEdit] = useState(false)
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState<'' | Category>('')
  const [page, setPage] = useState(1)
  const [pages, setPages] = useState(1)
  const [total, setTotal] = useState(0)
  const [reload, setReload] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Product | null>(null)
  const [form, setForm] = useState<FormState>(newForm())
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')
  const [details, setDetails] = useState<Detail | null>(null)
  const [detailsLoading, setDetailsLoading] = useState(false)

  useEffect(() => {
    const abort = new AbortController()
    const timer = window.setTimeout(async () => {
      setLoading(true)
      try {
        const params = new URLSearchParams({ shop_id: String(shopId), page: String(page), page_size: '10' })
        if (search.trim()) params.set('q', search.trim())
        if (category) params.set('category', category)
        const response = await fetch('/api/products/?' + params, { credentials: 'include', signal: abort.signal })
        const data = await response.json() as ListResponse & { detail?: string }
        if (!response.ok) throw new Error(data.detail || 'Impossible de charger les produits.')
        setRecords(data.results)
        setStats(data.stats)
        setPages(data.pages)
        setTotal(data.total)
        setCanEdit(data.can_edit)
        setError('')
      } catch (err) {
        if (!abort.signal.aborted) setError(err instanceof Error ? err.message : 'Erreur réseau.')
      } finally {
        if (!abort.signal.aborted) setLoading(false)
      }
    }, 200)
    return () => { window.clearTimeout(timer); abort.abort() }
  }, [shopId, search, category, page, reload])

  function openCreate() {
    setEditing(null)
    setForm(newForm())
    setFormError('')
    setFormOpen(true)
    setNotice('')
  }
  function openEdit(product: Product) {
    setEditing(product)
    setForm(editForm(product))
    setFormError('')
    setFormOpen(true)
    setDetails(null)
    setNotice('')
  }
  async function showDetails(product: Product) {
    setDetailsLoading(true)
    setError('')
    try {
      const detail = await requestJSON<Detail>(product.id + '/?shop_id=' + shopId)
      setDetails(detail)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Impossible de consulter le produit.')
    } finally {
      setDetailsLoading(false)
    }
  }

  function field(key: keyof FormState, value: string | boolean) {
    setForm(current => ({ ...current, [key]: value }))
  }
  function integerField(key: 'purchase_price' | 'sale_price' | 'minimum_stock' | 'opening_quantity', value: string) {
    field(key, value.replace(/[^0-9]/g, ''))
  }
  function updateChassis(value: string) {
    const count = value.split(/\r?\n/).map(line => line.trim()).filter(Boolean).length
    setForm(current => ({ ...current, chassis_text: value, opening_quantity: String(count) }))
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saving) return
    setFormError('')
    setSaving(true)
    const shared = {
      name: form.category === 'MOTO' ? (form.brand + ' ' + form.model_name).trim() : form.name,
      brand: form.brand,
      model_name: form.model_name,
      compatible_models: form.compatible_models,
      variant: form.variant,
      sku: form.sku,
      unit: form.unit,
      purchase_price: Number(form.purchase_price || 0),
      sale_price: Number(form.sale_price || 0),
      minimum_stock: Number(form.minimum_stock || 0),
      shop_id: shopId,
    }
    try {
      if (editing) {
        await requestJSON<{ product: Product }>(editing.id + '/', {
          method: 'PATCH',
          body: JSON.stringify(shared),
        })
      } else {
        await requestJSON<{ product: Product }>('', {
          method: 'POST',
          body: JSON.stringify({
            ...shared,
            category: form.category,
            opening_quantity: Number(form.opening_quantity || 0),
            track_chassis: form.track_chassis,
            chassis_numbers: form.track_chassis
              ? form.chassis_text.split(/\r?\n/).map(v => v.trim()).filter(Boolean)
              : [],
          }),
        })
      }
      setFormOpen(false)
      setEditing(null)
      setNotice(editing ? 'Produit modifié avec succès.' : 'Produit enregistré dans la boutique GM.')
      setSearch('')
      setCategory('')
      setPage(1)
      setReload(v => v + 1)
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Enregistrement impossible.')
    } finally {
      setSaving(false)
    }
  }

  return <main className="workspace catalog-page">
    <div className="catalog-heading">
      <div>
        <p className="eyebrow">CATALOGUE DE LA BOUTIQUE</p>
        <h2>Produits & stock</h2>
        <p>Retrouvez vos motos, pièces détachées et accessoires au même endroit.</p>
      </div>
      {canEdit && <button className="catalog-btn-primary" type="button" onClick={openCreate}><Plus size={18}/> Nouveau produit</button>}
    </div>

    <div className="catalog-stats">
      {[
        { label: 'Produits enregistrés', value: stats.products, icon: Package, variant: 'blue' },
        { label: 'Unités disponibles', value: stats.units, icon: Boxes, variant: 'orange' },
        { label: 'Stock faible', value: stats.low_stock, icon: AlertTriangle, variant: 'amber' },
        { label: 'Ruptures de stock', value: stats.out_of_stock, icon: PackageX, variant: 'red' },
      ].map(({ label, value, icon: Icon, variant }) =>
        <div className="catalog-stat" key={label}>
          <div className="catalog-stat-top"><span>{label}</span><span className={'catalog-stat-icon ' + variant}><Icon size={20}/></span></div>
          <strong>{value.toLocaleString('fr-FR')}</strong>
        </div>
      )}
    </div>

    <section className="catalog-panel" aria-label="Liste des produits">
      <div className="catalog-toolbar">
        <div>
          <h3>Catalogue des produits</h3>
          <p>{total.toLocaleString('fr-FR')} résultat{total > 1 ? 's' : ''} trouvé{total > 1 ? 's' : ''}</p>
        </div>
        <div className="catalog-search"><Search size={18}/><input aria-label="Rechercher un produit" type="search" placeholder="Nom, marque, référence…" value={search} onChange={e => {setSearch(e.target.value);setPage(1)}}/></div>
      </div>
      <div className="catalog-categories" aria-label="Filtrer par catégorie">
        <Filter size={16}/>
        {[
          {key: '', label: 'Tous les produits'},
          {key: 'MOTO', label: 'Motos'},
          {key: 'PIECE', label: 'Pièces'},
          {key: 'ACCESSOIRE', label: 'Accessoires'},
        ].map(option =>
          <button type="button" key={option.key} className={category === option.key ? 'catalog-chip selected' : 'catalog-chip'} onClick={() => {setCategory(option.key as '' | Category);setPage(1)}}>
            {option.label}
          </button>
        )}
      </div>

      {notice && <div className="catalog-notice" role="status"><Check size={17}/>{notice}</div>}
      {error && <div className="catalog-error" role="alert">{error}<button type="button" onClick={() => setReload(v => v + 1)}>Réessayer</button></div>}
      {loading ? <div className="catalog-empty">Chargement du catalogue…</div> : records.length === 0 ? <div className="catalog-empty">
        <Package size={38} strokeWidth={1.5}/>
        <strong>Aucun produit trouvé</strong>
        <p>{search || category ? 'Modifiez vos filtres pour trouver un produit.' : 'Commencez par ajouter votre première moto, pièce ou accessoire.'}</p>
        {canEdit && !search && !category && <button type="button" className="catalog-btn-primary" onClick={openCreate}><Plus size={17}/> Ajouter un produit</button>}
      </div> : <>
        <div className="catalog-table-wrap">
          <table className="catalog-table">
            <thead><tr><th>Produit</th><th>Catégorie</th><th>Prix de vente</th><th>Stock</th><th>État</th><th className="catalog-action-col">Action</th></tr></thead>
            <tbody>{records.map(product => <tr key={product.id}>
              <td><div className="catalog-product-cell"><CategoryArt category={product.category}/><span><strong>{product.name}</strong><small>{product.sku || product.variant || 'Sans référence'}</small></span></div></td>
              <td><span className="catalog-kind">{categoryName(product.category)}</span></td>
              <td className="catalog-money">{formatFCFA(product.sale_price)}</td>
              <td><strong>{product.stock}</strong> <small>{product.unit}</small></td>
              <td><StockBadge product={product}/></td>
              <td><button type="button" className="catalog-link" onClick={() => showDetails(product)}>Détails <ArrowUpRight size={14}/></button></td>
            </tr>)}</tbody>
          </table>
        </div>
        <div className="catalog-mobile-products">
          {records.map(product => <div className="catalog-product-card" key={product.id}>
            <div className="catalog-product-card-top"><CategoryArt category={product.category}/><div><strong>{product.name}</strong><span>{categoryName(product.category)} · {product.sku || 'Sans référence'}</span></div><StockBadge product={product}/></div>
            <div className="catalog-product-card-bottom"><div><small>Prix de vente</small><strong>{formatFCFA(product.sale_price)}</strong></div><div><small>Stock</small><strong>{product.stock} {product.unit}</strong></div><button type="button" className="catalog-link" onClick={() => showDetails(product)}>Voir <ChevronRight size={17}/></button></div>
          </div>)}
        </div>
        <div className="catalog-pagination">
          <span>Page {page} sur {pages}</span>
          <div>
            <button type="button" aria-label="Page précédente" disabled={page === 1} onClick={() => setPage(v => v - 1)}><ChevronLeft size={18}/></button>
            <button type="button" aria-label="Page suivante" disabled={page === pages} onClick={() => setPage(v => v + 1)}><ChevronRight size={18}/></button>
          </div>
        </div>
      </>}
    </section>
    <p className="catalog-footnote"><Store size={15}/> Stock physique de la boutique GM. Les futures réceptions de Sogoniko et des fournisseurs seront enregistrées en P03.</p>

    {formOpen && <div className="catalog-overlay">
      <section className="catalog-dialog" role="dialog" aria-modal="true" aria-labelledby="catalog-dialog-title">
        <div className="catalog-dialog-header"><div><p className="eyebrow">GESTION DU CATALOGUE</p><h2 id="catalog-dialog-title">{editing ? 'Modifier le produit' : 'Nouveau produit'}</h2></div><button type="button" className="catalog-close" aria-label="Fermer" onClick={() => setFormOpen(false)}><X size={21}/></button></div>
        <form onSubmit={submit} className="catalog-form">
          {!editing && <div className="catalog-type-grid">
            {(['MOTO', 'PIECE', 'ACCESSOIRE'] as Category[]).map(cat => <button type="button" key={cat} className={form.category === cat ? 'catalog-type selected' : 'catalog-type'} onClick={() => setForm(newForm(cat))}>
              <CategoryArt category={cat}/><strong>{categoryName(cat)}</strong>
            </button>)}
          </div>}
          <div className="catalog-form-intro">
            <CategoryArt category={form.category}/>
            <div><strong>{categoryName(form.category)}</strong><p>Renseignez les informations essentielles.</p></div>
          </div>

          {form.category === 'MOTO' ? <>
            <label className="catalog-label">Marque *</label>
            <div className="catalog-choice-row">
              {brands.map(brand => <button type="button" key={brand} className={form.brand === brand ? 'catalog-chip selected' : 'catalog-chip'} onClick={() => {field('brand', brand);field('model_name', '')}}>{brand}</button>)}
              <button type="button" className={!brands.includes(form.brand) && form.brand ? 'catalog-chip selected' : 'catalog-chip'} onClick={() => {field('brand', '');field('model_name', '')}}>+ Autre</button>
            </div>
            <input className="catalog-input" aria-label="Nom de la marque" placeholder="Marque (ex. Jakarta)" required value={form.brand} maxLength={90} onChange={e => field('brand', e.target.value)}/>
            <label className="catalog-label">Modèle *</label>
            {models[form.brand]?.length > 0 && <div className="catalog-choice-row">
              {models[form.brand].map(model => <button type="button" className={form.model_name === model ? 'catalog-chip selected' : 'catalog-chip'} key={model} onClick={() => field('model_name', model)}>{model}</button>)}
            </div>}
            <input className="catalog-input" placeholder="Ex. 110-3" value={form.model_name} required maxLength={90} onChange={e => field('model_name', e.target.value)}/>
          </> : <>
            <label className="catalog-label" htmlFor="catalog-name">Nom {form.category === 'PIECE' ? 'de la pièce' : 'de l’accessoire'} *</label>
            <input id="catalog-name" className="catalog-input" required maxLength={160} placeholder={form.category === 'PIECE' ? 'Ex. Plaquette de frein' : 'Ex. Casque noir'} value={form.name} onChange={e => field('name', e.target.value)}/>
            {form.category === 'PIECE' && <>
              <label className="catalog-label" htmlFor="catalog-compat">Moto(s) compatible(s) (facultatif)</label>
              <input id="catalog-compat" className="catalog-input" maxLength={200} placeholder="Ex. Jakarta, Haojue, Apsonic" value={form.compatible_models} onChange={e => field('compatible_models', e.target.value)}/>
            </>}
          </>}

          <div className="catalog-form-grid">
            <div><label className="catalog-label" htmlFor="catalog-buy">Prix d'achat (FCFA)</label><input id="catalog-buy" className="catalog-input" inputMode="numeric" placeholder="0" value={form.purchase_price} onChange={e => integerField('purchase_price', e.target.value)}/></div>
            <div><label className="catalog-label" htmlFor="catalog-sell">Prix de vente (FCFA)</label><input id="catalog-sell" className="catalog-input" inputMode="numeric" placeholder="0" value={form.sale_price} onChange={e => integerField('sale_price', e.target.value)}/></div>
          </div>
          {!editing && <div className="catalog-form-grid">
            <div><label className="catalog-label" htmlFor="catalog-qty">Quantité initiale</label><input id="catalog-qty" className="catalog-input" inputMode="numeric" value={form.opening_quantity} readOnly={form.track_chassis} onChange={e => integerField('opening_quantity', e.target.value)}/></div>
            <div><label className="catalog-label" htmlFor="catalog-minimum">Alerte stock faible</label><input id="catalog-minimum" className="catalog-input" inputMode="numeric" value={form.minimum_stock} onChange={e => integerField('minimum_stock', e.target.value)}/></div>
          </div>}
          {editing && <div className="catalog-form-grid">
            <div><label className="catalog-label" htmlFor="catalog-minimum-edit">Alerte stock faible</label><input id="catalog-minimum-edit" className="catalog-input" inputMode="numeric" value={form.minimum_stock} onChange={e => integerField('minimum_stock', e.target.value)}/></div>
            <div><label className="catalog-label">Stock actuel</label><div className="catalog-readonly">{editing.stock} {editing.unit}</div></div>
          </div>}

          <details className="catalog-more">
            <summary>Plus d'options (facultatif)</summary>
            <div className="catalog-form-grid">
              <div><label className="catalog-label" htmlFor="catalog-sku">Référence / code-barres</label><input id="catalog-sku" className="catalog-input" maxLength={64} placeholder="Ex. MOTO-110" value={form.sku} onChange={e => field('sku', e.target.value)}/></div>
              <div><label className="catalog-label" htmlFor="catalog-unit">Unité de vente</label><select id="catalog-unit" className="catalog-input" value={form.unit} onChange={e => field('unit', e.target.value)}>{units.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></div>
            </div>
            <label className="catalog-label" htmlFor="catalog-variant">Variante / couleur</label>
            <input id="catalog-variant" className="catalog-input" maxLength={90} placeholder="Ex. Rouge" value={form.variant} onChange={e => field('variant', e.target.value)}/>
          </details>
          {form.category === 'MOTO' && <div className="catalog-chassis">
            <label className="catalog-checkbox"><input type="checkbox" checked={form.track_chassis} disabled={Boolean(editing)} onChange={e => {setForm(current => ({...current, track_chassis: e.target.checked, opening_quantity: '0', chassis_text: ''}))}}/> Suivre les numéros de châssis</label>
            {form.track_chassis && !editing && <>
              <p>Un numéro par ligne. La quantité initiale est calculée automatiquement.</p>
              <textarea className="catalog-input" rows={4} placeholder={'JKA1100001\nJKA1100002'} value={form.chassis_text} onChange={e => updateChassis(e.target.value)}/>
            </>}
            {editing && form.track_chassis && <p>Les nouveaux châssis seront ajoutés lors des réceptions en P03.</p>}
          </div>}
          {editing && <p className="catalog-form-help">Le stock ne peut pas être modifié ici. Il évolue uniquement par une entrée, une vente ou un inventaire validé.</p>}
          {formError && <div className="catalog-error" role="alert">{formError}</div>}
          <div className="catalog-form-actions">
            <button type="button" className="catalog-btn-outline" onClick={() => setFormOpen(false)}>Annuler</button>
            <button type="submit" className="catalog-btn-primary" disabled={saving}><Check size={17}/>{saving ? 'Enregistrement…' : editing ? 'Enregistrer les modifications' : 'Enregistrer le produit'}</button>
          </div>
        </form>
      </section>
    </div>}

    {detailsLoading && <div className="catalog-overlay"><div className="catalog-detail-loader">Chargement des détails…</div></div>}
    {details && <div className="catalog-overlay">
      <section className="catalog-dialog catalog-detail" role="dialog" aria-modal="true" aria-labelledby="catalog-detail-title">
        <div className="catalog-dialog-header"><div><p className="eyebrow">FICHE PRODUIT</p><h2 id="catalog-detail-title">{details.product.name}</h2></div><button type="button" className="catalog-close" aria-label="Fermer" onClick={() => setDetails(null)}><X size={21}/></button></div>
        <div className="catalog-detail-head"><CategoryArt category={details.product.category}/><span>{categoryName(details.product.category)}</span><StockBadge product={details.product}/></div>
        <div className="catalog-detail-grid">
          <div><small>Prix d'achat</small><strong>{formatFCFA(details.product.purchase_price)}</strong></div>
          <div><small>Prix de vente</small><strong>{formatFCFA(details.product.sale_price)}</strong></div>
          <div><small>Stock GM</small><strong>{details.product.stock} {details.product.unit}</strong></div>
          <div><small>Référence</small><strong>{details.product.sku || '—'}</strong></div>
        </div>
        {details.chassis.length > 0 && <div className="catalog-detail-section"><h3>Numéros de châssis ({details.chassis.length})</h3><div className="catalog-chassis-list">{details.chassis.map(item => <span key={item.number}>{item.number} · {item.status === 'AVAILABLE' ? 'Disponible' : 'Vendu'}</span>)}</div></div>}
        <div className="catalog-detail-section"><h3><Clock3 size={17}/> Derniers mouvements de stock</h3>
          {details.movements.length ? details.movements.map((entry, i) => <div className="catalog-movement" key={i}><div><strong>{entry.kind === 'INITIAL' ? 'Stock initial' : entry.kind}</strong><small>{new Date(entry.date).toLocaleDateString('fr-FR')} · {entry.user}</small></div><strong>{entry.quantity_delta > 0 ? '+' : ''}{entry.quantity_delta} · Solde {entry.quantity_after}</strong></div>) : <p>Aucun mouvement enregistré.</p>}
        </div>
        {canEdit && <button type="button" className="catalog-btn-primary catalog-edit-button" onClick={() => openEdit(details.product)}><Pencil size={17}/> Modifier ce produit</button>}
      </section>
    </div>}
  </main>
}
