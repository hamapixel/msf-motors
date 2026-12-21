import { describe, expect, it } from 'vitest'
import { categoryName, formatFCFA } from './productUtils'

describe('catalogue', () => {
  it('utilise les noms commerciaux en français', () => {
    expect(categoryName('MOTO')).toBe('Moto')
    expect(categoryName('PIECE')).toBe('Pièce détachée')
    expect(categoryName('ACCESSOIRE')).toBe('Accessoire')
  })
  it('affiche le franc CFA sans centimes', () => {
    expect(formatFCFA(575000).replace(/[\s\u202f]/g, ' ')).toBe('575 000 FCFA')
    expect(formatFCFA(0)).toBe('0 FCFA')
  })
})
