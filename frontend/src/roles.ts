export type Role = 'OWNER' | 'ADMIN' | 'SELLER'
export const roleName = (role: Role): string =>
  ({ OWNER: 'Propriétaire', ADMIN: 'Administrateur', SELLER: 'Vendeur' })[role]
