import { describe, expect, it } from 'vitest'
import { roleName } from './roles'

describe('rôles', () => {
  it('affiche les trois rôles en français', () => {
    expect(roleName('OWNER')).toBe('Propriétaire')
    expect(roleName('ADMIN')).toBe('Administrateur')
    expect(roleName('SELLER')).toBe('Vendeur')
  })
})
