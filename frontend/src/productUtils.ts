export type Category = 'MOTO' | 'PIECE' | 'ACCESSOIRE'

export function categoryName(category: Category): string {
  return ({ MOTO: 'Moto', PIECE: 'Pièce détachée', ACCESSOIRE: 'Accessoire' })[category]
}

export function formatFCFA(value: number): string {
  return value.toLocaleString('fr-FR') + ' FCFA'
}
