import {
  Utensils, ShoppingBasket, Car, ShoppingBag, Film, HeartPulse, GraduationCap, House, Zap, Plane, Repeat, Tag,
  Briefcase, Laptop, Store, TrendingUp, Gift, Target, ShieldCheck, Wallet, Coffee, Music, Dumbbell, Baby, PawPrint,
  Gamepad2, Smartphone, Wrench, Bus, Shirt, Landmark, Bike,
} from 'lucide-react'

export const ICONS = {
  utensils: Utensils, 'shopping-basket': ShoppingBasket, car: Car, 'shopping-bag': ShoppingBag, film: Film,
  'heart-pulse': HeartPulse, 'graduation-cap': GraduationCap, home: House, zap: Zap, plane: Plane, repeat: Repeat,
  tag: Tag, briefcase: Briefcase, laptop: Laptop, store: Store, 'trending-up': TrendingUp, gift: Gift, target: Target,
  shield: ShieldCheck, wallet: Wallet, coffee: Coffee, music: Music, dumbbell: Dumbbell, baby: Baby, paw: PawPrint,
  gamepad: Gamepad2, phone: Smartphone, wrench: Wrench, bus: Bus, shirt: Shirt, bank: Landmark, bike: Bike,
}
export const ICON_NAMES = Object.keys(ICONS)

export function Icon({ name, className = 'h-4 w-4', ...rest }) {
  const C = ICONS[name] || Tag
  return <C className={className} aria-hidden="true" {...rest} />
}

export function CategoryBadge({ icon, color = '#94A3B8', size = 'h-8 w-8' }) {
  return (
    <span className={`inline-flex ${size} shrink-0 items-center justify-center rounded-lg`} style={{ background: `${color}26`, color }}>
      <Icon name={icon} />
    </span>
  )
}
