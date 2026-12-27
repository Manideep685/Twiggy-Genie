import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Bot, Search, ShoppingBag, MapPin, Clock3, Star, Leaf,
  Send, Plus, Utensils, Sparkles, RefreshCw, ShieldCheck,
  X, CheckCircle2, AlertCircle, LogOut, MessageCircle,
  ChevronRight, Trash2, ClipboardList, Package, Truck
} from 'lucide-react'

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

const money = n => `₹${Number(n || 0).toLocaleString('en-IN')}`

const getError = e =>
  e?.detail
    ? (typeof e.detail === 'string' ? e.detail : e.detail.message || JSON.stringify(e.detail))
    : e?.message || 'Something went wrong.'

export default function App() {
  const [token, setToken] = useState(localStorage.getItem('twiggy_token') || '')
  const [profile, setProfile] = useState(null)

  const [setup, setSetup] = useState({
    city: 'Hyderabad',
    diet: 'veg',
    allergens: '',
    budget: 1000
  })

  const [restaurants, setRestaurants] = useState([])
  const [query, setQuery] = useState('')
  const [cuisine, setCuisine] = useState('')
  const [onlyOpen, setOnlyOpen] = useState(false)

  const [selected, setSelected] = useState(null)
  const [menu, setMenu] = useState([])

  const [cart, setCart] = useState({ items: [], total: 0 })
  const [preview, setPreview] = useState(null)
  const [highValueConfirmed, setHighValueConfirmed] = useState(false)

  // Order tracking
  const [orders, setOrders] = useState([])
  const [selectedOrder, setSelectedOrder] = useState(null)
  const [ordersBusy, setOrdersBusy] = useState(false)

  const [chatInput, setChatInput] = useState('')
  const [chatMessages, setChatMessages] = useState([
    {
      role: 'assistant',
      text: 'Hi! I’m Twiggy Genie 🌿 Tell me what you feel like eating, or ask me to find restaurants, explore menus, and manage your cart.'
    }
  ])

  const [sessionId] = useState(() => crypto.randomUUID())

  const [busy, setBusy] = useState(false)
  const [chatBusy, setChatBusy] = useState(false)

  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [tab, setTab] = useState('discover')

  // API helper
  const api = useCallback(async (path, options = {}) => {
    const headers = {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers
    }

    const response = await fetch(`${API}${path}`, {
      ...options,
      headers
    })

    const data = await response.json().catch(() => ({}))

    if (!response.ok) {
      throw new Error(getError(data))
    }

    return data
  }, [token])

  // Refresh profile
  const refreshProfile = useCallback(async () => {
    if (!token) return

    try {
      const p = await api('/api/me')

      setProfile(p)

      setSetup(s => ({
        ...s,
        city: p.city || s.city,
        diet: p.diet || s.diet,
        budget: p.budget ?? s.budget
      }))
    } catch {
      localStorage.removeItem('twiggy_token')
      setToken('')
      setProfile(null)
    }
  }, [api, token])

  // Refresh cart
  const refreshCart = useCallback(async () => {
    if (!token) return

    try {
      setCart(await api('/api/cart/'))
    } catch (e) {
      setError(getError(e))
    }
  }, [api, token])

  // Refresh order history
  const refreshOrders = useCallback(async () => {
    if (!token) return

    setOrdersBusy(true)

    try {
      const data = await api('/api/orders/')
      setOrders(data.orders || [])
    } catch (e) {
      setError(getError(e))
    } finally {
      setOrdersBusy(false)
    }
  }, [api, token])

  useEffect(() => {
    if (!token) return

    refreshProfile()
    refreshCart()
    refreshOrders()
  }, [token, refreshProfile, refreshCart, refreshOrders])

  useEffect(() => {
    if (notice || error) {
      const t = setTimeout(() => {
        setNotice('')
        setError('')
      }, 4500)

      return () => clearTimeout(t)
    }
  }, [notice, error])

  // Create user profile
  const createProfile = async e => {
    e.preventDefault()
    setBusy(true)
    setError('')

    try {
      const response = await fetch(`${API}/api/eval/token`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          diet: setup.diet,
          allergens: setup.allergens.split(',').map(x => x.trim()).filter(Boolean),
          city: setup.city.trim(),
          budget: Number(setup.budget)
        })
      })

      const result = await response.json()

      if (!response.ok) {
        throw new Error(getError(result))
      }

      const accessToken = result.access_token || result.token

      localStorage.setItem('twiggy_token', accessToken)
      setToken(accessToken)
      setProfile(result.profile)

      setNotice('Your food profile is ready. Let’s discover something delicious!')
    } catch (e) {
      setError(getError(e))
    } finally {
      setBusy(false)
    }
  }

  // Search restaurants
  const searchRestaurants = async () => {
    setBusy(true)
    setError('')

    try {
      const params = new URLSearchParams()
      const text = query.trim()

      let city = profile?.city || setup.city

      if (text) {
        const match = text.match(/\bin\s+(.+?)(?:\s+(?:please|only))?$/i)

        if (match && /restaurant|places|food|hotels/i.test(text)) {
          city = match[1].trim()
        } else {
          city = text
            .replace(/^(find|search|show|list|explore)\s+/i, '')
            .replace(/\s+(restaurants?|places|near me)$/i, '')
            .trim()
        }
      }

      if (/near me/i.test(text)) {
        city = profile?.city || setup.city
      }

      if (city) params.set('city', city)
      if (cuisine) params.set('cuisine', cuisine)
      if (onlyOpen) params.set('only_open', 'true')

      if (/\b(vegetarian|veg)\b/i.test(text)) {
        params.set('veg_only', 'true')
      }

      const data = await api(`/api/restaurants/?${params}`)

      setRestaurants(data.restaurants || [])
      setSelected(null)
      setMenu([])
    } catch (e) {
      setError(getError(e))
    } finally {
      setBusy(false)
    }
  }

  // Open restaurant menu
  const openMenu = async restaurant => {
    setSelected(restaurant)
    setTab('discover')
    setBusy(true)
    setError('')

    try {
      const data = await api(`/api/restaurants/${restaurant.id}/menu`)
      setMenu(data.menu || [])
    } catch (e) {
      setError(getError(e))
      setMenu([])
    } finally {
      setBusy(false)
    }
  }

  // Add dish
  const addDish = async dish => {
    setBusy(true)
    setError('')

    try {
      await api(
        `/api/cart/add?dish_id=${encodeURIComponent(dish.id)}&quantity=1`,
        { method: 'POST' }
      )

      await refreshCart()
      setPreview(null)

      setNotice(`${dish.name} added to your cart.`)
    } catch (e) {
      setError(getError(e))
    } finally {
      setBusy(false)
    }
  }

  // Remove individual dish
  const removeDish = async dishId => {
    if (!window.confirm('Remove this dish from your cart?')) return

    setBusy(true)
    setError('')

    try {
      await api(`/api/cart/${encodeURIComponent(dishId)}`, {
        method: 'DELETE'
      })

      await refreshCart()
      setPreview(null)

      setNotice('Dish removed from your cart.')
    } catch (e) {
      setError(getError(e))
    } finally {
      setBusy(false)
    }
  }

  // Clear entire cart
  const clearCart = async () => {
    if (!window.confirm('Are you sure you want to clear your entire cart?')) return

    setBusy(true)
    setError('')

    try {
      await api('/api/cart/clear', {
        method: 'DELETE'
      })

      await refreshCart()
      setPreview(null)

      setNotice('Your cart has been cleared.')
    } catch (e) {
      setError(getError(e))
    } finally {
      setBusy(false)
    }
  }

  // Preview order
  const makePreview = async () => {
    setBusy(true)
    setError('')

    try {
      const p = await api('/api/orders/preview', {
        method: 'POST'
      })

      setPreview(p)
      setHighValueConfirmed(false)
      setTab('cart')
    } catch (e) {
      setError(getError(e))
    } finally {
      setBusy(false)
    }
  }

  // Place order
  const placeOrder = async () => {
    if (!preview?.confirmation_id) return

    if (preview.budget_exceeded) {
      setError('Your order exceeds your set budget. Please adjust your cart.')
      return
    }

    if (preview.extra_confirmation_required && !highValueConfirmed) {
      setError('Please confirm the additional high-value order confirmation.')
      return
    }

    if (!window.confirm(`Place this order for ${money(preview.total_amount)}? This action cannot be undone.`)) {
      return
    }

    setBusy(true)
    setError('')

    try {
      const result = await api('/api/orders/place', {
        method: 'POST',
        body: JSON.stringify({
          confirmation_id: preview.confirmation_id,
          confirm_high_value: !!highValueConfirmed
        })
      })

      setNotice(`Order #${result.order_id} placed successfully!`)
      setPreview(null)

      await refreshCart()
      await refreshOrders()

      setSelectedOrder(null)
      setTab('orders')

      setChatMessages(m => [
        ...m,
        {
          role: 'assistant',
          text: `Your order #${result.order_id} is placed. Total: ${money(result.total_amount)}. Happy eating! 🎉`
        }
      ])
    } catch (e) {
      setError(getError(e))
    } finally {
      setBusy(false)
    }
  }

  // Track order details
  const trackOrder = async orderId => {
    setOrdersBusy(true)
    setError('')

    try {
      const data = await api(`/api/orders/${encodeURIComponent(orderId)}`)
      setSelectedOrder(data.order || data)
      setTab('orders')
    } catch (e) {
      setError(getError(e))
    } finally {
      setOrdersBusy(false)
    }
  }

  // Cancel order
  const cancelOrder = async orderId => {
    if (!window.confirm(`Are you sure you want to cancel order #${orderId}?`)) {
      return
    }

    setOrdersBusy(true)
    setError('')

    try {
      const data = await api(
        `/api/orders/${encodeURIComponent(orderId)}/cancel`,
        { method: 'POST' }
      )

      setNotice(data.message || `Order #${orderId} cancelled.`)

      await refreshOrders()

      if (selectedOrder?.id === orderId || selectedOrder?.order_id === orderId) {
        await trackOrder(orderId)
      }
    } catch (e) {
      setError(getError(e))
    } finally {
      setOrdersBusy(false)
    }
  }

  // AI chat
  const sendChat = async e => {
    e?.preventDefault()

    const message = chatInput.trim()

    if (!message || chatBusy) return

    setChatInput('')
    setChatMessages(m => [...m, { role: 'user', text: message }])
    setChatBusy(true)
    setError('')

    try {
      const result = await api('/api/chat', {
        method: 'POST',
        body: JSON.stringify({
          message,
          session_id: sessionId
        })
      })

      setChatMessages(m => [
        ...m,
        { role: 'assistant', text: result.reply || 'I’m here to help!' }
      ])

      await refreshCart()
    } catch (e) {
      setChatMessages(m => [
        ...m,
        { role: 'assistant', text: `Sorry, I hit a problem: ${getError(e)}` }
      ])
    } finally {
      setChatBusy(false)
    }
  }

  // Logout
  const logout = () => {
    localStorage.removeItem('twiggy_token')
    setToken('')
    setProfile(null)
    setRestaurants([])
    setSelected(null)
    setPreview(null)
    setCart({ items: [], total: 0 })
    setOrders([])
    setSelectedOrder(null)
    setTab('discover')

    setChatMessages([
      {
        role: 'assistant',
        text: 'Welcome back! Set up your food profile to begin.'
      }
    ])
  }

  const shownRestaurants = useMemo(() => restaurants, [restaurants])

  // Welcome screen
  if (!token) {
    return (
      <main className="welcome-screen">
        <div className="welcome-card">
          <div className="brand-mark"><Utensils size={25} /></div>
          <div className="eyebrow">YOUR AI FOOD COMPANION</div>

          <h1>Good food.<br /><em>Good mood.</em></h1>

          <p className="welcome-copy">
            Meet Twiggy Genie — discover restaurants, find dishes that fit your preferences, and order with a little help from AI.
          </p>

          <form onSubmit={createProfile} className="profile-form">
            <label>
              Where are you ordering?
              <input
                value={setup.city}
                onChange={e => setSetup({ ...setup, city: e.target.value })}
                placeholder="e.g. Hyderabad"
                required
              />
            </label>

            <div className="form-row">
              <label>
                Food preference
                <select
                  value={setup.diet}
                  onChange={e => setSetup({ ...setup, diet: e.target.value })}
                >
                  <option value="veg">Vegetarian</option>
                  <option value="jain">Jain</option>
                  <option value="eggetarian">Eggetarian</option>
                  <option value="nonveg">Non-vegetarian</option>
                </select>
              </label>

              <label>
                Budget (₹)
                <input
                  type="number"
                  min="0"
                  value={setup.budget}
                  onChange={e => setSetup({ ...setup, budget: e.target.value })}
                />
              </label>
            </div>

            <label>
              Allergies <span className="optional">(comma separated)</span>
              <input
                value={setup.allergens}
                onChange={e => setSetup({ ...setup, allergens: e.target.value })}
                placeholder="e.g. peanuts, dairy"
              />
            </label>

            <button className="primary full" disabled={busy}>
              {busy ? 'Preparing your profile…' : 'Start exploring'}
              <ChevronRight size={18} />
            </button>
          </form>

          <p className="privacy-note">
            <ShieldCheck size={14} /> Your preferences help Twiggy filter unsuitable dishes.
          </p>

          <div className="welcome-foot">Powered by your food choices, guided by AI.</div>
        </div>

        <div className="welcome-art">
          <div className="art-orbit orbit-one" />
          <div className="art-orbit orbit-two" />
          <div className="plate">🥗</div>
          <div className="floating-note note-one">Fresh picks ✨</div>
          <div className="floating-note note-two">Made for you 🌿</div>
          <div className="art-caption">A little magic<br />on every menu.</div>
        </div>

        {error && (
          <div className="toast error">
            <AlertCircle size={17} />{error}
          </div>
        )}
      </main>
    )
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="logo">
          <span className="logo-icon"><Utensils size={19} /></span>
          <span>Twiggy<span className="logo-light">Genie</span></span>
        </div>

        <div className="side-label">WORKSPACE</div>

        <button
          className={`nav-item ${tab === 'discover' ? 'active' : ''}`}
          onClick={() => setTab('discover')}
        >
          <Search size={18} /> Discover
        </button>

        <button
          className={`nav-item ${tab === 'cart' ? 'active' : ''}`}
          onClick={() => setTab('cart')}
        >
          <ShoppingBag size={18} /> My cart
          <span className="nav-count">
            {cart.items?.reduce((n, i) => n + i.quantity, 0) || 0}
          </span>
        </button>

        <button
          className={`nav-item ${tab === 'orders' ? 'active' : ''}`}
          onClick={() => {
            setTab('orders')
            setSelectedOrder(null)
            refreshOrders()
          }}
        >
          <ClipboardList size={18} /> My Orders
          <span className="nav-count">{orders.length}</span>
        </button>

        <button
          className={`nav-item ${tab === 'assistant' ? 'active' : ''}`}
          onClick={() => setTab('assistant')}
        >
          <Bot size={18} /> AI assistant <span className="live-dot" />
        </button>

        <div className="sidebar-bottom">
          <div className="profile-mini">
            <div className="avatar">
              {profile?.diet === 'nonveg' ? '🍗' : profile?.diet === 'jain' ? '🥬' : '🌱'}
            </div>

            <div>
              <strong>{profile?.city || setup.city}</strong>
              <small>{profile?.diet || setup.diet} · {money(profile?.budget || setup.budget)}</small>
            </div>
          </div>

          <button className="logout" onClick={logout}>
            <LogOut size={16} /> Sign out
          </button>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div>
            <div className="breadcrumb">
              TWIGGY GENIE <span>/</span> {tab.toUpperCase()}
            </div>

            <h2>
              {tab === 'discover'
                ? 'Discover your next favourite'
                : tab === 'cart'
                  ? 'Your food basket'
                  : tab === 'orders'
                    ? 'Your orders'
                    : 'Talk to your food genie'}
            </h2>
          </div>

          <div className="top-actions">
            <div className="location-pill">
              <MapPin size={15} />{profile?.city || setup.city}
            </div>

            <button className="cart-top" onClick={() => setTab('cart')}>
              <ShoppingBag size={18} />
              <span>{cart.items?.reduce((n, i) => n + i.quantity, 0) || 0}</span>
            </button>
          </div>
        </header>

        <div className="content-area">
          {tab === 'discover' && (
            <>
              <section className="hero-banner">
                <div className="hero-text">
                  <div className="hero-kicker"><Sparkles size={14} /> CURATED FOR YOUR CRAVINGS</div>
                  <h1>What's on your<br /><em>plate today?</em></h1>
                  <p>Find something delicious, without the endless scrolling.</p>
                  <button onClick={() => setTab('assistant')} className="hero-cta">
                    Ask Twiggy Genie <ChevronRight size={16} />
                  </button>
                </div>

                <div className="hero-food">🍜</div>
                <div className="hero-spark spark-a">✳</div>
                <div className="hero-spark spark-b">✦</div>
              </section>

              <section className="search-panel">
                <div className="search-input">
                  <Search size={18} />
                  <input
                    value={query}
                    onChange={e => setQuery(e.target.value)}
                    onKeyDown={e => e.key === 'Enter' && searchRestaurants()}
                    placeholder={`Search city (default: ${profile?.city || setup.city})`}
                  />
                </div>

                <select value={cuisine} onChange={e => setCuisine(e.target.value)}>
                  <option value="">All cuisines</option>
                  {['Indian', 'Chinese', 'Italian', 'South Indian', 'North Indian', 'Continental', 'Fast Food', 'Mexican', 'Cafe', 'Desserts'].map(x => (
                    <option key={x}>{x}</option>
                  ))}
                </select>

                <label className="open-toggle">
                  <input
                    type="checkbox"
                    checked={onlyOpen}
                    onChange={e => setOnlyOpen(e.target.checked)}
                  />
                  Open now
                </label>

                <button className="primary search-btn" onClick={searchRestaurants} disabled={busy}>
                  {busy ? <RefreshCw className="spin" size={16} /> : <Search size={16} />}
                  Search
                </button>
              </section>

              <div className="section-heading">
                <div>
                  <div className="eyebrow">GOOD TASTE STARTS HERE</div>
                  <h3>{selected ? selected.name : 'Restaurants to explore'}</h3>
                </div>

                {selected
                  ? (
                    <button className="text-btn" onClick={() => { setSelected(null); setMenu([]) }}>
                      <ChevronRight className="back-arrow" size={15} /> Back to restaurants
                    </button>
                  )
                  : <span className="muted-count">{shownRestaurants.length} places found</span>}
              </div>

              {selected ? (
                <>
                  <div className="restaurant-detail">
                    <div className="restaurant-emoji">🍽️</div>
                    <div>
                      <strong>{selected.name}</strong>
                      <p><MapPin size={13} />{selected.city} · {selected.cuisine}</p>
                    </div>
                    <span className={`status ${selected.is_open ? 'open' : 'closed'}`}>
                      {selected.is_open ? 'Open' : 'Closed'}
                    </span>
                  </div>

                  <div className="dish-grid">
                    {menu.map(d => (
                      <article className="dish-card" key={d.id}>
                        <div className="dish-visual">
                          <span className={`veg-indicator ${d.veg_type === 'veg' ? 'veg' : 'nonveg'}`} />
                          <span className="dish-code">{d.id}</span>
                          <div className="dish-emoji">{d.veg_type === 'veg' ? '🥘' : '🍛'}</div>
                        </div>

                        <div className="dish-info">
                          <div className="dish-title-row">
                            <h4>{d.name}</h4>
                            <strong>{money(d.price)}</strong>
                          </div>

                          <div className="dish-meta">
                            <span><Star size={13} />{d.rating ?? '—'}</span>
                            <span><Clock3 size={13} />{d.prep_minutes} min</span>
                            {d.jain_friendly && <span><Leaf size={13} /> Jain</span>}
                          </div>

                          {d.allergens?.length > 0 && (
                            <div className="allergen-line">
                              Contains: {d.allergens.join(', ')}
                            </div>
                          )}

                          <button
                            className="add-button"
                            disabled={!selected.is_open || busy}
                            onClick={() => addDish(d)}
                          >
                            <Plus size={15} /> Add to cart
                          </button>
                        </div>
                      </article>
                    ))}
                  </div>

                  {menu.length === 0 && !busy && (
                    <div className="empty-state">No menu items found.</div>
                  )}
                </>
              ) : (
                <div className="restaurant-grid">
                  {shownRestaurants.map((r, i) => (
                    <article
                      className="restaurant-card"
                      key={r.id}
                      onClick={() => openMenu(r)}
                    >
                      <div className={`restaurant-cover cover-${i % 5}`}>
                        <span className="cover-tag">{r.cuisine}</span>
                        <span className="cover-emoji">{['🍲', '🥘', '🍜', '🍛', '🥗'][i % 5]}</span>
                        <span className={`status ${r.is_open ? 'open' : 'closed'}`}>
                          {r.is_open ? 'Open' : 'Closed'}
                        </span>
                      </div>

                      <div className="restaurant-info">
                        <div className="restaurant-name">
                          <h4>{r.name}</h4>
                          <span><Star size={14} fill="currentColor" />{Number(r.rating || 0).toFixed(1)}</span>
                        </div>

                        <p><MapPin size={13} />{r.city} · {r.cuisine}</p>

                        <div className="restaurant-foot">
                          <span>Restaurant ID · {r.id}</span>
                          <button>View menu <ChevronRight size={14} /></button>
                        </div>
                      </div>
                    </article>
                  ))}
                </div>
              )}

              {!selected && shownRestaurants.length === 0 && !busy && (
                <div className="empty-state">
                  No restaurants found. Try another city or clear a filter.
                </div>
              )}
            </>
          )}

          {/* CART */}
          {tab === 'cart' && (
            <section className="cart-layout">
              <div className="cart-list">
                <div className="section-heading">
                  <div>
                    <div className="eyebrow">READY WHEN YOU ARE</div>
                    <h3>Cart items <span className="item-count">({cart.items?.length || 0})</span></h3>
                  </div>

                  <div style={{ display: 'flex', gap: '12px' }}>
                    <button className="text-btn" onClick={refreshCart} disabled={busy}>
                      <RefreshCw size={14} /> Refresh
                    </button>

                    <button
                      className="text-btn"
                      onClick={clearCart}
                      disabled={!cart.items?.length || busy}
                    >
                      <Trash2 size={14} /> Clear Cart
                    </button>
                  </div>
                </div>

                {cart.items?.length ? (
                  cart.items.map(item => (
                    <div className="cart-row" key={item.dish_id}>
                      <div className="cart-food-icon">🍽️</div>

                      <div className="cart-item-main">
                        <strong>{item.dish_name}</strong>
                        <small>{item.dish_id} · Qty {item.quantity}</small>
                      </div>

                      <div style={{ display: 'flex', alignItems: 'center', gap: '15px' }}>
                        <strong>{money(item.subtotal ?? item.price * item.quantity)}</strong>

                        <button
                          className="text-btn"
                          onClick={() => removeDish(item.dish_id)}
                          disabled={busy}
                          title="Remove item"
                        >
                          <Trash2 size={17} />
                        </button>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="empty-cart">
                    <div>🧺</div>
                    <h3>Your cart is waiting</h3>
                    <p>Explore restaurants and add something tasty.</p>
                    <button className="primary" onClick={() => setTab('discover')}>
                      Explore restaurants
                    </button>
                  </div>
                )}
              </div>

              <aside className="summary-card">
                <div className="eyebrow">ORDER SUMMARY</div>
                <h3>Almost delicious.</h3>

                <div className="summary-line">
                  <span>Items total</span>
                  <strong>{money(cart.total)}</strong>
                </div>

                <div className="summary-line">
                  <span>Delivery fee</span>
                  <span className="free">Calculated at checkout</span>
                </div>

                <div className="summary-divider" />

                <div className="summary-line total-line">
                  <span>Cart total</span>
                  <strong>{money(cart.total)}</strong>
                </div>

                <p className="budget-note">
                  Your set budget: {money(profile?.budget || setup.budget)}
                </p>

                <button
                  className="primary full"
                  disabled={!cart.items?.length || busy}
                  onClick={makePreview}
                >
                  Review order <ChevronRight size={17} />
                </button>

                <div className="safe-note">
                  <ShieldCheck size={15} /> Your order is not placed until you confirm.
                </div>

                {preview && (
                  <div className="preview-box">
                    <div className="preview-head">
                      <CheckCircle2 size={17} /> Order preview ready
                    </div>

                    <p>Confirmation ID</p>
                    <code>{preview.confirmation_id}</code>

                    <div className="summary-line">
                      <span>Preview total</span>
                      <strong>{money(preview.total_amount)}</strong>
                    </div>

                    <small>
                      Expires in {preview.expires_in_minutes} minutes.
                      {preview.budget_exceeded ? ' This is above your set budget.' : ''}
                    </small>

                    {preview.extra_confirmation_required && (
                      <label className="confirm-check">
                        <input
                          type="checkbox"
                          checked={highValueConfirmed}
                          onChange={e => setHighValueConfirmed(e.target.checked)}
                        />
                        I approve this order above ₹2,000.
                      </label>
                    )}

                    <button
                      className="primary full place-btn"
                      onClick={placeOrder}
                      disabled={busy || preview.budget_exceeded}
                    >
                      Confirm & place order
                    </button>

                    <button
                      className="cancel-preview"
                      onClick={() => setPreview(null)}
                    >
                      Cancel preview
                    </button>
                  </div>
                )}
              </aside>
            </section>
          )}

          {/* MY ORDERS */}
          {tab === 'orders' && (
            <section className="orders-layout">
              <div className="cart-list">
                <div className="section-heading">
                  <div>
                    <div className="eyebrow">YOUR FOOD JOURNEY</div>
                    <h3>My Orders</h3>
                  </div>

                  <button
                    className="text-btn"
                    onClick={refreshOrders}
                    disabled={ordersBusy}
                  >
                    <RefreshCw size={14} className={ordersBusy ? 'spin' : ''} />
                    Refresh
                  </button>
                </div>

                {ordersBusy && orders.length === 0 ? (
                  <div className="empty-state">Loading your orders...</div>
                ) : orders.length > 0 ? (
                  orders.map(order => {
                    const orderId = order.order_id ?? order.id
                    const status = String(order.status || 'PLACED').toUpperCase()

                    return (
                      <article className="cart-row" key={orderId}>
                        <div className="cart-food-icon">
                          <Package size={23} />
                        </div>

                        <div className="cart-item-main">
                          <strong>Order #{orderId}</strong>

                          <small>
                            {order.items?.length || 0} item(s)
                            {order.created_at
                              ? ` · ${new Date(order.created_at).toLocaleString('en-IN')}`
                              : ''}
                          </small>

                          <small>
                            Status: <strong>{status}</strong>
                          </small>
                        </div>

                        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '9px' }}>
                          <strong>{money(order.total_amount)}</strong>

                          <button
                            className="text-btn"
                            onClick={() => trackOrder(orderId)}
                            disabled={ordersBusy}
                          >
                            <Truck size={14} /> Track Order
                          </button>

                          {!['CANCELLED', 'DELIVERED'].includes(status) && (
                            <button
                              className="text-btn"
                              onClick={() => cancelOrder(orderId)}
                              disabled={ordersBusy}
                            >
                              <X size={14} /> Cancel
                            </button>
                          )}
                        </div>
                      </article>
                    )
                  })
                ) : (
                  <div className="empty-cart">
                    <div>📦</div>
                    <h3>No orders yet</h3>
                    <p>Your placed orders will appear here.</p>
                    <button className="primary" onClick={() => setTab('discover')}>
                      Explore restaurants
                    </button>
                  </div>
                )}
              </div>

              {selectedOrder && (
                <aside className="summary-card">
                  <div className="eyebrow">ORDER DETAILS</div>
                  <h3>Order #{selectedOrder.order_id ?? selectedOrder.id}</h3>

                  <div className="summary-line">
                    <span>Current status</span>
                    <strong>{selectedOrder.status || 'PLACED'}</strong>
                  </div>

                  <div className="summary-divider" />

                  <div className="preview-head">
                    <Package size={17} /> Items
                  </div>

                  {(selectedOrder.items || []).map((item, index) => (
                    <div className="summary-line" key={item.dish_id || index}>
                      <span>
                        {item.dish_name || item.name || 'Dish'} × {item.quantity || 1}
                      </span>
                      <strong>
                        {money(item.subtotal ?? item.price)}
                      </strong>
                    </div>
                  ))}

                  <div className="summary-divider" />

                  <div className="summary-line total-line">
                    <span>Order total</span>
                    <strong>{money(selectedOrder.total_amount)}</strong>
                  </div>

                  <div className="safe-note">
                    <Truck size={15} />
                    Order status is shown from the saved order record. Live GPS tracking is not available.
                  </div>

                  <button
                    className="primary full"
                    onClick={() => setSelectedOrder(null)}
                  >
                    Close details
                  </button>
                </aside>
              )}
            </section>
          )}

          {/* AI ASSISTANT */}
          {tab === 'assistant' && (
            <section className="assistant-layout">
              <div className="chat-card">
                <div className="chat-header">
                  <div className="bot-avatar"><Bot size={21} /></div>

                  <div>
                    <strong>Twiggy Genie</strong>
                    <small><span className="live-dot" /> AI food assistant · Online</small>
                  </div>

                  <span className="powered">GEMINI + MCP</span>
                </div>

                <div className="chat-body">
                  {chatMessages.map((m, i) => (
                    <div className={`message ${m.role}`} key={i}>
                      <div className="message-avatar">
                        {m.role === 'assistant' ? <Bot size={16} /> : 'You'}
                      </div>
                      <div className="message-bubble">{m.text}</div>
                    </div>
                  ))}

                  {chatBusy && (
                    <div className="message assistant">
                      <div className="message-avatar"><Bot size={16} /></div>
                      <div className="message-bubble typing">
                        <i /><i /><i /> Twiggy is thinking
                      </div>
                    </div>
                  )}
                </div>

                <form className="chat-composer" onSubmit={sendChat}>
                  <input
                    value={chatInput}
                    onChange={e => setChatInput(e.target.value)}
                    placeholder="Ask for a restaurant, dish, or add something to your cart…"
                  />

                  <button className="send-button" disabled={!chatInput.trim() || chatBusy}>
                    <Send size={17} />
                  </button>
                </form>

                <div className="chat-hints">
                  <button onClick={() => setChatInput('Find open vegetarian restaurants near me')}>
                    🌱 Veg restaurants
                  </button>
                  <button onClick={() => setChatInput('Suggest something under my budget')}>
                    💸 Under my budget
                  </button>
                  <button onClick={() => setChatInput('View my cart')}>
                    🛍️ View my cart
                  </button>
                </div>
              </div>

              <aside className="assistant-side">
                <div className="side-tip">
                  <Sparkles size={18} />
                  <h3>Try asking</h3>
                  <p>“Find me a highly rated South Indian restaurant in Hyderabad.”</p>
                  <p>“Show me the cheapest vegetarian dishes.”</p>
                  <p>“Add one masala dosa to my cart.”</p>
                </div>

                <div className="side-tip profile-tip">
                  <ShieldCheck size={18} />
                  <h3>Your food profile</h3>

                  <div className="profile-detail">
                    <span>Preference</span>
                    <strong>{profile?.diet}</strong>
                  </div>

                  <div className="profile-detail">
                    <span>City</span>
                    <strong>{profile?.city}</strong>
                  </div>

                  <div className="profile-detail">
                    <span>Budget</span>
                    <strong>{money(profile?.budget)}</strong>
                  </div>

                  <div className="profile-detail">
                    <span>Allergies</span>
                    <strong>{profile?.allergens?.join(', ') || 'None added'}</strong>
                  </div>
                </div>
              </aside>
            </section>
          )}
        </div>
      </main>

      {notice && (
        <div className="toast success">
          <CheckCircle2 size={17} />{notice}
          <button onClick={() => setNotice('')}><X size={15} /></button>
        </div>
      )}

      {error && (
        <div className="toast error">
          <AlertCircle size={17} />{error}
          <button onClick={() => setError('')}><X size={15} /></button>
        </div>
      )}

      <button
        className="floating-chat"
        onClick={() => setTab('assistant')}
        aria-label="Open AI assistant"
      >
        <MessageCircle size={21} />
      </button>
    </div>
  )
}