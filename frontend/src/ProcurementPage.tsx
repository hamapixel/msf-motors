import { useEffect, useState, type FormEvent } from 'react'
import {
  Truck, PackagePlus, ClipboardCheck, Plus, Search, CheckCircle2, X, Boxes,
  ChevronLeft, ChevronRight, FileText, Store, Wallet, AlertCircle,
  ReceiptText, RefreshCw, Printer, Upload, Download
} from 'lucide-react'
import { formatFCFA } from './productUtils'
import './procurement.css'

type Source = 'SOGONIKO' | 'SUPPLIER'
type State = 'DRAFT' | 'PARTIAL' | 'RECEIVED'
type Supplier = { id: number; name: string; phone: string }
type ProductOption = {
  id: number; name: string; category: string; stock: number;
  purchase_price: number; track_chassis: boolean; unit: string
}
type OrderRow = {
  id: number; source: Source; state: State; shop_id: number; reference: string;
  supplier_name: string; supplier_id: number | null; created_at: string; note: string
}
type OrderLine = {
  id: number; product_id: number; name: string; category: string; unit: string;
  track_chassis: boolean; ordered_quantity: number; received_quantity: number; remaining: number; unit_cost: number
}
type ReceiptRow = { id: number; reference: string; total_cost: number; amount_paid: number; created_at: string }
type OrderDetail = OrderRow & {
  lines: OrderLine[]; receipts: ReceiptRow[]; received_cost: number;
  paid: number; debt: number; quantity_ordered: number; quantity_received: number
}
type DraftLine = { product: ProductOption; quantity: string; unit_cost: string }

const stages: Record<State, string> = {
  DRAFT: 'En attente',
  PARTIAL: 'Réception partielle',
  RECEIVED: 'Réception terminée',
}
const sources: Record<Source, string> = {
  SOGONIKO: 'Dépôt Sogoniko',
  SUPPLIER: 'Fournisseur extérieur',
}

function csrfCookie(): string {
  return decodeURIComponent(document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.slice(10) || '')
}
async function procurementApi<T>(path: string, options: RequestInit = {}): Promise<T> {
  const isWrite = Boolean(options.method && options.method !== 'GET')
  if (isWrite) {
    const csrf = await fetch('/api/auth/csrf/', { credentials: 'include' })
    if (!csrf.ok) throw new Error('La session a expiré. Reconnectez-vous.')
  }
  const headers = new Headers(options.headers)
  if (isWrite) {
    headers.set('X-CSRFToken', csrfCookie())
    headers.set('Content-Type', 'application/json')
  }
  const response = await fetch('/api/procurements/' + path, { ...options, credentials: 'include', headers })
  const data: T & { detail?: string } = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || 'Impossible de terminer cette opération.')
  return data
}
function qty(value: string): string {
  return value.replace(/[^0-9]/g, '')
}
function sourceIcon(source: Source) {
  return source === 'SOGONIKO' ? <Truck size={21}/> : <Store size={21}/>
}

export default function ProcurementPage({ shopId }: { shopId: number }) {
  const [orders, setOrders] = useState<OrderRow[]>([])
  const [suppliers, setSuppliers] = useState<Supplier[]>([])
  const [page, setPage] = useState(1)
  const [pages, setPages] = useState(1)
  const [total, setTotal] = useState(0)
  const [state, setState] = useState<'' | State>('')
  const [reload, setReload] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [creating, setCreating] = useState(false)
  const [source, setSource] = useState<Source>('SOGONIKO')
  const [supplierId, setSupplierId] = useState('')
  const [reference, setReference] = useState('')
  const [note, setNote] = useState('')
  const [draftLines, setDraftLines] = useState<DraftLine[]>([])
  const [productSearch, setProductSearch] = useState('')
  const [importErrors, setImportErrors] = useState<{ row: number; detail: string }[]>([])
  const [importSummary, setImportSummary] = useState('')
  const [importing, setImporting] = useState(false)
  const [suggestions, setSuggestions] = useState<ProductOption[]>([])
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')
  const [supplierName, setSupplierName] = useState('')
  const [supplierPhone, setSupplierPhone] = useState('')
  const [addingSupplier, setAddingSupplier] = useState(false)
  const [detail, setDetail] = useState<OrderDetail | null>(null)
  const [receiving, setReceiving] = useState(false)
  const [receiptRef, setReceiptRef] = useState('')
  const [receiptQty, setReceiptQty] = useState<Record<number, string>>({})
  const [serialTexts, setSerialTexts] = useState<Record<number, string>>({})
  const [amountPaid, setAmountPaid] = useState('0')

  useEffect(() => {
    const abort = new AbortController()
    setLoading(true)
    const params = new URLSearchParams({ shop_id: String(shopId), page: String(page) })
    if (state) params.set('state', state)
    procurementApi<{ results: OrderRow[]; page: number; pages: number; total: number }>('orders/?' + params)
      .then(data => {
        if (!abort.signal.aborted) {
          setOrders(data.results); setPages(data.pages); setTotal(data.total); setError('')
        }
      })
      .catch(err => { if (!abort.signal.aborted) setError(err instanceof Error ? err.message : 'Erreur de chargement.') })
      .finally(() => { if (!abort.signal.aborted) setLoading(false) })
    return () => abort.abort()
  }, [shopId, page, state, reload])

  useEffect(() => {
    procurementApi<{ results: Supplier[] }>('suppliers/?shop_id=' + shopId)
      .then(data => setSuppliers(data.results))
      .catch(() => {})
  }, [shopId])

  useEffect(() => {
    if (!creating) return
    const abort = new AbortController()
    const timer = window.setTimeout(async () => {
      const params = new URLSearchParams({ shop_id: String(shopId), page_size: '20' })
      if (productSearch.trim()) params.set('q', productSearch.trim())
      try {
        const response = await fetch('/api/products/?' + params, { credentials: 'include', signal: abort.signal })
        if (!response.ok) throw new Error('Produits indisponibles.')
        const data = await response.json() as { results: ProductOption[] }
        if (!abort.signal.aborted) setSuggestions(data.results)
      } catch {
        if (!abort.signal.aborted) setSuggestions([])
      }
    }, 220)
    return () => { window.clearTimeout(timer); abort.abort() }
  }, [creating, productSearch, shopId])

  useEffect(() => {
    if (!creating && !detail) return
    const previous = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    function escape(event: KeyboardEvent) {
      if (event.key === 'Escape' && !saving) { setCreating(false); setDetail(null); setReceiving(false) }
    }
    document.addEventListener('keydown', escape)
    return () => { document.body.style.overflow = previous; document.removeEventListener('keydown', escape) }
  }, [creating, detail, saving])

  function startOrder() {
    setCreating(true); setSource('SOGONIKO'); setSupplierId(''); setReference('')
    setNote(''); setDraftLines([]); setProductSearch(''); setFormError(''); setNotice('')
    setAddingSupplier(false)
    setImportErrors([])
    setImportSummary('')
  }
  function addProduct(product: ProductOption) {
    setDraftLines(rows => rows.some(row => row.product.id === product.id) ? rows : [
      ...rows, { product, quantity: '1', unit_cost: String(product.purchase_price) },
    ])
    setProductSearch('')
  }
  function updateLine(productId: number, key: 'quantity' | 'unit_cost', value: string) {
    setDraftLines(rows => rows.map(row => row.product.id === productId ? { ...row, [key]: qty(value) } : row))
  }
  async function importFile(event: import('react').ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!file) return
    setImportErrors([])
    setImportSummary('')
    setFormError('')
    setImporting(true)
    try {
      const csrf = await fetch('/api/auth/csrf/', { credentials: 'include' })
      if (!csrf.ok) throw new Error('Session indisponible.')
      const data = new FormData()
      data.append('shop_id', String(shopId))
      data.append('file', file)
      const response = await fetch('/api/procurements/import-preview/', {
        method: 'POST', credentials: 'include',
        headers: { 'X-CSRFToken': csrfCookie() }, body: data,
      })
      const payload = await response.json() as {
        results?: (ProductOption & { product_id: number; row: number; quantity: number; unit_cost: number })[]
        errors?: { row: number; detail: string }[]
        detail?: string
      }
      if (!response.ok) throw new Error(payload.detail || 'Import impossible.')
      const preview = payload.results || []
      const errors = payload.errors || []
      const existing = new Set(draftLines.map(row => row.product.id))
      const accepted = preview.filter(row => {
        if (existing.has(row.product_id)) {
          errors.push({ row: row.row, detail: 'Produit déjà présent dans le bon : ' + row.name })
          return false
        }
        existing.add(row.product_id)
        return true
      })
      setDraftLines(rows => [
        ...rows,
        ...accepted.map(item => ({
          product: {
            id: item.product_id, name: item.name, category: item.category,
            stock: item.stock, purchase_price: item.purchase_price,
            track_chassis: item.track_chassis, unit: item.unit,
          },
          quantity: String(item.quantity), unit_cost: String(item.unit_cost),
        })),
      ])
      setImportErrors(errors)
      setImportSummary(accepted.length + ' ligne(s) importée(s) dans le bon. Aucune entrée de stock n’a été créée.')
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Impossible de lire ce fichier.')
    } finally {
      setImporting(false)
      event.target.value = ''
    }
  }
  function downloadTemplate() {
    const csv = 'Produit;Quantité;Prix achat\\nJakarta 110;30;350000\\nPneu;10;5000\\n'
    const blob = new Blob(['\\uFEFF' + csv], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = 'modele-approvisionnement-msf.csv'
    anchor.click()
    URL.revokeObjectURL(url)
  }

  async function createSupplier() {
    setFormError('')
    if (!supplierName.trim()) { setFormError('Saisissez le nom du fournisseur.'); return }
    setSaving(true)
    try {
      const res = await procurementApi<{ supplier: Supplier }>('suppliers/', {
        method: 'POST', body: JSON.stringify({ shop_id: shopId, name: supplierName, phone: supplierPhone }),
      })
      setSuppliers(rows => [...rows, res.supplier].sort((a, b) => a.name.localeCompare(b.name)))
      setSupplierId(String(res.supplier.id))
      setSupplierName(''); setSupplierPhone(''); setAddingSupplier(false)
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Ajout impossible.')
    } finally { setSaving(false) }
  }
  async function createOrder(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError('')
    if (!draftLines.length) { setFormError('Ajoutez au moins un produit.'); return }
    if (source === 'SUPPLIER' && !supplierId) { setFormError('Choisissez un fournisseur.'); return }
    setSaving(true)
    try {
      const data = await procurementApi<{ order: OrderDetail }>('orders/', {
        method: 'POST',
        body: JSON.stringify({
          shop_id: shopId, source, supplier_id: source === 'SUPPLIER' ? Number(supplierId) : null,
          reference, note,
          lines: draftLines.map(row => ({
            product_id: row.product.id, quantity: Number(row.quantity),
            unit_cost: Number(row.unit_cost),
          })),
        }),
      })
      setCreating(false); setNotice('Bon ' + data.order.reference + ' enregistré. Le stock reste inchangé jusqu’à la réception.')
      setPage(1); setState(''); setReload(n => n + 1)
    } catch (err) { setFormError(err instanceof Error ? err.message : 'Création impossible.') }
    finally { setSaving(false) }
  }
  async function openOrder(id: number) {
    setError('')
    try {
      const response = await procurementApi<{ order: OrderDetail }>('orders/' + id + '/?shop_id=' + shopId)
      setDetail(response.order)
      setReceiving(false); setFormError('')
    } catch (err) { setError(err instanceof Error ? err.message : 'Bon indisponible.') }
  }
  function startReceipt() {
    if (!detail) return
    setReceiving(true)
    setFormError('')
    setReceiptRef('')
    setAmountPaid('0')
    setSerialTexts({})
    setReceiptQty(Object.fromEntries(detail.lines.filter(line => line.remaining > 0).map(line => [line.id, String(line.remaining)])))
  }
  function updateSerial(line: OrderLine, value: string) {
    const count = value.split(/\r?\n/).map(n => n.trim()).filter(Boolean).length
    setSerialTexts(old => ({ ...old, [line.id]: value }))
    setReceiptQty(old => ({ ...old, [line.id]: String(count) }))
  }
  async function submitReceipt(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!detail) return
    setSaving(true); setFormError('')
    try {
      const lines = detail.lines.filter(line => Number(receiptQty[line.id] || '0') > 0).map(line => ({
        line_id: line.id, quantity: Number(receiptQty[line.id]),
        chassis_numbers: line.track_chassis ? (serialTexts[line.id] || '').split(/\r?\n/).map(n => n.trim()).filter(Boolean) : [],
      }))
      if (!lines.length) throw new Error('Au moins une quantité reçue doit être supérieure à zéro.')
      const result = await procurementApi<{ order: OrderDetail; receipt: { reference: string; debt: number } }>(
        'orders/' + detail.id + '/receive/',
        { method: 'POST', body: JSON.stringify({
          shop_id: shopId, reference: receiptRef.trim(), amount_paid: Number(amountPaid || '0'),
          lines,
        }) },
      )
      setReceiving(false)
      setDetail(result.order)
      setNotice('Réception ' + result.receipt.reference + ' validée : stock GM actualisé.')
      setReload(n => n + 1)
    } catch (err) { setFormError(err instanceof Error ? err.message : 'Réception impossible.') }
    finally { setSaving(false) }
  }
  const draftQuantity = draftLines.reduce((sum, row) => sum + (Number(row.quantity) || 0), 0)
  const draftCost = draftLines.reduce((sum, row) => sum + (Number(row.quantity) || 0) * (Number(row.unit_cost) || 0), 0)
  const receiptCost = detail?.lines.reduce((sum, line) => sum + (Number(receiptQty[line.id] || '0') || 0) * line.unit_cost, 0) || 0

  return <main className="workspace procurement-page">
    <div className="proc-heading">
      <div><p className="eyebrow">STOCK DE LA BOUTIQUE GM</p><h2>Approvisionnements</h2><p>Sogoniko, fournisseurs et bons de réception en un seul endroit.</p></div>
      <button type="button" className="catalog-btn-primary" onClick={startOrder}><Plus size={18}/> Nouveau bon</button>
    </div>
    <div className="proc-feature-grid">
      <div><span className="proc-feature-icon"><Truck size={22}/></span><strong>Depuis Sogoniko</strong><p>Commandez et réceptionnez les motos pour GM.</p></div>
      <div><span className="proc-feature-icon"><Store size={22}/></span><strong>Achats fournisseurs</strong><p>Commandes, paiements partiels et dettes à régler.</p></div>
      <div><span className="proc-feature-icon"><ClipboardCheck size={22}/></span><strong>Stock fiable</strong><p>Seules les quantités réellement reçues entrent en stock.</p></div>
    </div>
    <section className="proc-panel">
      <div className="proc-panel-header">
        <div><h3>Bons d'approvisionnement</h3><p>{total} document{total > 1 ? 's' : ''}</p></div>
        <button className="proc-refresh" aria-label="Actualiser" type="button" onClick={() => setReload(v => v + 1)}><RefreshCw size={18}/></button>
      </div>
      <div className="proc-tabs">
        {[
          { key: '', label: 'Tous' }, { key: 'DRAFT', label: 'En attente' },
          { key: 'PARTIAL', label: 'Réceptions partielles' }, { key: 'RECEIVED', label: 'Terminés' },
        ].map(tab => <button type="button" key={tab.key} aria-pressed={state === tab.key} className={state === tab.key ? 'proc-tab selected' : 'proc-tab'} onClick={() => { setState(tab.key as '' | State); setPage(1) }}>{tab.label}</button>)}
      </div>
      {notice && <div className="catalog-notice" role="status"><CheckCircle2 size={18}/>{notice}</div>}
      {error && <div className="catalog-error" role="alert">{error}<button onClick={() => setReload(n => n + 1)}>Réessayer</button></div>}
      {loading ? <div className="proc-empty">Chargement des documents…</div> : orders.length === 0 ? <div className="proc-empty">
        <Boxes size={39}/><strong>Aucun bon enregistré</strong><p>Créez un bon de commande, puis validez la livraison pour ajouter les marchandises au stock.</p>
      </div> : <div className="proc-orders">
        {orders.map(order => <div className="proc-order" key={order.id}>
          <span className="proc-order-icon">{sourceIcon(order.source)}</span>
          <div className="proc-order-main"><strong>{order.reference}</strong><small>{order.supplier_name} · {new Date(order.created_at).toLocaleDateString('fr-FR')}</small></div>
          <span className={'proc-status status-' + order.state.toLowerCase()}>{stages[order.state]}</span>
          <button className="proc-outline-button" type="button" onClick={() => openOrder(order.id)}>{order.state === 'RECEIVED' ? 'Consulter' : 'Réceptionner'} <ChevronRight size={16}/></button>
        </div>)}
      </div>}
      <div className="catalog-pagination"><span>Page {page} sur {pages}</span><div><button aria-label="Page précédente" type="button" disabled={page <= 1} onClick={() => setPage(n => n - 1)}><ChevronLeft size={18}/></button><button aria-label="Page suivante" type="button" disabled={page >= pages} onClick={() => setPage(n => n + 1)}><ChevronRight size={18}/></button></div></div>
    </section>
    <p className="catalog-footnote"><Store size={15}/> Le dépôt de Sogoniko est une provenance, pas un deuxième stock. Aucun magasinier requis.</p>

    {creating && <div className="proc-overlay">
      <section className="proc-dialog" role="dialog" aria-modal="true" aria-labelledby="proc-new-title">
        <div className="proc-dialog-head"><div><p className="eyebrow">NOUVEL APPROVISIONNEMENT</p><h2 id="proc-new-title">Préparer un bon de commande</h2><p>Le stock ne sera mis à jour qu'à la réception.</p></div><button type="button" className="proc-icon-btn" aria-label="Fermer" disabled={saving} onClick={() => setCreating(false)}><X size={20}/></button></div>
        <form className="proc-dialog-form" onSubmit={createOrder}>
          <div className="proc-dialog-scroll">
            <div className="proc-source-row">
              {(['SOGONIKO', 'SUPPLIER'] as Source[]).map(src => <button type="button" key={src} aria-pressed={src === source} className={src === source ? 'proc-source selected' : 'proc-source'} onClick={() => setSource(src)}>{sourceIcon(src)}<span><strong>{sources[src]}</strong><small>{src === 'SOGONIKO' ? 'Livraison du dépôt vers GM' : 'Achat auprès d’un fournisseur'}</small></span></button>)}
            </div>
            <div className="proc-form-grid">
              <div className="proc-field"><label htmlFor="proc-ref"><FileText size={15}/> Référence de commande (facultatif)</label><input id="proc-ref" maxLength={64} value={reference} onChange={e => setReference(e.target.value)} placeholder="Auto si laissé vide"/></div>
              {source === 'SUPPLIER' ? <div className="proc-field"><label htmlFor="proc-supplier"><Store size={15}/> Fournisseur *</label><select id="proc-supplier" required value={supplierId} onChange={e => setSupplierId(e.target.value)}><option value="">Choisir un fournisseur</option>{suppliers.map(sup => <option key={sup.id} value={sup.id}>{sup.name}</option>)}</select><button className="proc-text-button" type="button" onClick={() => setAddingSupplier(v => !v)}>{addingSupplier ? 'Masquer' : '+ Ajouter un fournisseur'}</button></div> : <div className="proc-source-hint"><Truck size={20}/><span>Provenance : dépôt de Sogoniko. Aucun paiement fournisseur créé.</span></div>}
            </div>
            {source === 'SUPPLIER' && addingSupplier && <div className="proc-add-supplier">
              <div className="proc-form-grid"><div className="proc-field"><label htmlFor="proc-supplier-name">Nom fournisseur</label><input id="proc-supplier-name" maxLength={160} value={supplierName} onChange={e => setSupplierName(e.target.value)} placeholder="Entreprise ou commerçant"/></div><div className="proc-field"><label htmlFor="proc-supplier-phone">Téléphone (facultatif)</label><input id="proc-supplier-phone" maxLength={40} value={supplierPhone} onChange={e => setSupplierPhone(e.target.value)} placeholder="Numéro de contact"/></div></div><button type="button" className="proc-outline-button" disabled={saving} onClick={createSupplier}><Plus size={16}/> Ajouter le fournisseur</button>
            </div>}
            <div className="proc-section-title proc-import-title">
              <div><h3>Articles commandés</h3><p>Ajoutez plusieurs motos, pièces et accessoires sur le même bon.</p></div>
              <div className="proc-import-actions">
                <button className="proc-text-button" type="button" onClick={downloadTemplate}><Download size={16}/> Modèle CSV</button>
                <label className="proc-upload-button"><Upload size={16}/>{importing ? 'Lecture…' : 'Importer Excel / CSV'}
                  <input type="file" accept=".xlsx,.csv" disabled={importing} onChange={importFile} aria-label="Importer les produits depuis Excel ou CSV"/>
                </label>
              </div>
            </div>
            {importSummary && <div className="catalog-notice"><CheckCircle2 size={17}/>{importSummary}</div>}
            {importErrors.length > 0 && <div className="proc-import-errors" role="alert">
              <strong>{importErrors.length} ligne(s) à corriger dans le fichier :</strong>
              {importErrors.slice(0,5).map(error => <span key={error.row}>Ligne {error.row} : {error.detail}</span>)}
            </div>
            <div className="proc-product-search"><Search size={18}/><input aria-label="Rechercher des produits à ajouter" value={productSearch} onChange={e => setProductSearch(e.target.value)} placeholder="Rechercher une moto, pièce, référence…"/></div>
            <div className="proc-suggestions">{suggestions.filter(p => !draftLines.some(line => line.product.id === p.id)).slice(0,8).map(p => <button type="button" key={p.id} onClick={() => addProduct(p)}><PackagePlus size={17}/><span>{p.name}<small>Stock GM : {p.stock}</small></span><Plus size={17}/></button>)}{!suggestions.length && <span className="proc-search-empty">Aucun produit trouvé. Créez d'abord la fiche dans Produits & stock.</span>}</div>
            <div className="proc-draft-list">
              {draftLines.map(row => <div className="proc-draft-row" key={row.product.id}>
                <div className="proc-draft-label"><strong>{row.product.name}</strong><small>{row.product.category === 'MOTO' ? 'Moto' : row.product.category === 'PIECE' ? 'Pièce' : 'Accessoire'} · Stock GM : {row.product.stock}</small></div>
                <div className="proc-field"><label htmlFor={'proc-qty-' + row.product.id}>Quantité</label><input id={'proc-qty-' + row.product.id} required inputMode="numeric" value={row.quantity} onChange={e => updateLine(row.product.id, 'quantity', e.target.value)}/></div>
                <div className="proc-field"><label htmlFor={'proc-price-' + row.product.id}>Prix unitaire (FCFA)</label><input id={'proc-price-' + row.product.id} inputMode="numeric" value={row.unit_cost} onChange={e => updateLine(row.product.id, 'unit_cost', e.target.value)}/></div>
                <button type="button" aria-label={'Retirer ' + row.product.name} className="proc-delete" onClick={() => setDraftLines(rows => rows.filter(line => line.product.id !== row.product.id))}><X size={18}/></button>
              </div>)}
              {draftLines.length === 0 && <div className="proc-search-empty">Sélectionnez les produits à commander ci-dessus.</div>}
            </div>
            <div className="proc-field"><label htmlFor="proc-note">Note (facultatif)</label><input id="proc-note" maxLength={255} value={note} onChange={e => setNote(e.target.value)} placeholder="Ex. Livraison prévue demain"/></div>
          </div>
          <div className="proc-dialog-footer">
            {formError && <div className="catalog-error" role="alert">{formError}</div>}
            <div className="proc-footer-row"><span>{draftQuantity.toLocaleString('fr-FR')} unité(s) · Total estimé : <strong>{formatFCFA(draftCost)}</strong></span><button type="button" className="proc-outline-button" disabled={saving} onClick={() => setCreating(false)}>Annuler</button><button type="submit" className="catalog-btn-primary" disabled={saving || draftLines.length === 0}><CheckCircle2 size={17}/>{saving ? 'Enregistrement…' : 'Enregistrer le bon'}</button></div>
          </div>
        </form>
      </section>
    </div>}

    {detail && <div className="proc-overlay">
      <section className="proc-dialog" role="dialog" aria-modal="true" aria-labelledby="proc-detail-title">
        <div className="proc-dialog-head"><div><p className="eyebrow">{receiving ? 'VALIDATION DU STOCK' : 'DÉTAIL DU BON'}</p><h2 id="proc-detail-title">{detail.reference}</h2><p>{detail.supplier_name} · {stages[detail.state]}</p></div><button type="button" className="proc-icon-btn" aria-label="Fermer" disabled={saving} onClick={() => {setDetail(null);setReceiving(false)}}><X size={20}/></button></div>
        {!receiving ? <div className="proc-dialog-scroll proc-detail-scroll">
          <div className="proc-print-panel">
            <div className="proc-print-heading"><strong>MSF MOTORS</strong><span>BON DE COMMANDE</span></div>
            <p>Référence : {detail.reference} · Destination : Boutique GM · Provenance : {detail.supplier_name}</p>
            <div className="proc-detail-stats"><div><small>Commandées</small><strong>{detail.quantity_ordered}</strong></div><div><small>Reçues</small><strong>{detail.quantity_received}</strong></div><div><small>Reste</small><strong>{detail.quantity_ordered - detail.quantity_received}</strong></div></div>
            <div className="proc-detail-table-wrap"><table className="proc-detail-table"><thead><tr><th>Article</th><th>Commandé</th><th>Reçu</th><th>Restant</th><th>PU</th></tr></thead><tbody>{detail.lines.map(line => <tr key={line.id}><td>{line.name}</td><td>{line.ordered_quantity}</td><td>{line.received_quantity}</td><td>{line.remaining}</td><td>{formatFCFA(line.unit_cost)}</td></tr>)}</tbody></table></div>
          </div>
          <div className="proc-section-title"><h3>Réceptions enregistrées</h3></div>
          {detail.receipts.length ? detail.receipts.map(receipt => <div className="proc-receipt-history" key={receipt.id}><ReceiptText size={19}/><div><strong>{receipt.reference}</strong><small>{new Date(receipt.created_at).toLocaleDateString('fr-FR')} · {formatFCFA(receipt.total_cost)}</small></div><strong>Payé : {formatFCFA(receipt.amount_paid)}</strong></div>) : <p className="proc-empty-short">Aucune livraison reçue pour le moment.</p>}
          {detail.source === 'SUPPLIER' && <div className="proc-debt"><Wallet size={19}/><span>Reste à payer sur les réceptions</span><strong>{formatFCFA(detail.debt)}</strong></div>}
        </div> : <form className="proc-dialog-form" onSubmit={submitReceipt}>
          <div className="proc-dialog-scroll">
            <div className="proc-field"><label htmlFor="proc-delivery-ref"><FileText size={16}/> N° du bon de livraison ou de facture *</label><input id="proc-delivery-ref" required maxLength={80} placeholder="Ex. BL-SOG-001" value={receiptRef} onChange={e => setReceiptRef(e.target.value)}/></div>
            <div className="proc-section-title"><div><h3>Quantités réellement reçues</h3><p>Vérifiez chaque ligne. Laissez zéro si la marchandise n'est pas encore arrivée.</p></div></div>
            {detail.lines.filter(line => line.remaining > 0).map(line => <div className="proc-receive-row" key={line.id}>
              <div className="proc-draft-label"><strong>{line.name}</strong><small>En attente : {line.remaining} {line.unit}</small></div>
              <div className="proc-field"><label htmlFor={'proc-rec-qty-' + line.id}>Reçues</label><input id={'proc-rec-qty-' + line.id} inputMode="numeric" readOnly={line.track_chassis} value={receiptQty[line.id] ?? '0'} onChange={e => setReceiptQty(old => ({...old, [line.id]: qty(e.target.value)}))}/></div>
              {line.track_chassis && <div className="proc-field proc-serial-field"><label htmlFor={'proc-chassis-' + line.id}>Numéros de châssis (un par ligne)</label><textarea id={'proc-chassis-' + line.id} rows={3} value={serialTexts[line.id] || ''} onChange={e => updateSerial(line, e.target.value)} placeholder="Un numéro par moto"/></div>}
            </div>)}
            {detail.source === 'SUPPLIER' && <div className="proc-form-grid">
              <div className="proc-field"><label htmlFor="proc-paid"><Wallet size={16}/> Montant déjà payé (FCFA)</label><input id="proc-paid" inputMode="numeric" value={amountPaid} onChange={e => setAmountPaid(qty(e.target.value))}/></div>
              <div className="proc-cost-card"><small>Valeur reçue</small><strong>{formatFCFA(receiptCost)}</strong><small>Reste : {formatFCFA(Math.max(0, receiptCost - Number(amountPaid || 0)))}</small></div>
            </div>}
            <div className="proc-validation-hint"><AlertCircle size={19}/><span>Valider cette réception ajoute les marchandises au stock de GM. Un bon déjà enregistré ne pourra pas créer une deuxième entrée.</span></div>
          </div>
          <div className="proc-dialog-footer">{formError && <div className="catalog-error" role="alert">{formError}</div>}<div className="proc-footer-row"><span>Stock mis à jour uniquement après validation</span><button type="button" className="proc-outline-button" disabled={saving} onClick={() => setReceiving(false)}>Retour</button><button type="submit" className="catalog-btn-primary" disabled={saving}><CheckCircle2 size={17}/>{saving ? 'Validation…' : 'Valider la réception'}</button></div></div>
        </form>}
        {!receiving && <div className="proc-dialog-footer"><div className="proc-footer-row"><span>{detail.source === 'SUPPLIER' ? 'Dette enregistrée : ' + formatFCFA(detail.debt) : 'Transfert interne sans paiement fournisseur'}</span><button type="button" className="proc-outline-button" onClick={() => window.print()}><Printer size={17}/> Imprimer</button>{detail.state !== 'RECEIVED' && <button type="button" className="catalog-btn-primary" onClick={startReceipt}><PackagePlus size={17}/> Réceptionner</button>}</div></div>}
      </section>
    </div>}
  </main>
}
