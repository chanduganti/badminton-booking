const $ = (id) => document.getElementById(id);

const state = {
  session: null,
  selectedDate: '',
  selectedSlot: null,
  pendingRegId: '',
  lookupRegId: '',
  dailyBooking: null,
  bookings: [],
};

function isoDateOffset(days) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function formatDate(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
  });
}

function toast(msg, type = 'info') {
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.textContent = msg;
  $('toast-container').append(el);
  setTimeout(() => el.remove(), 3500);
}

function setMessage(msg = '', isSuccess = false) {
  const el = $('message');
  if (!msg) {
    el.hidden = true;
    el.textContent = '';
    el.className = 'alert';
    return;
  }
  el.textContent = msg;
  el.className = isSuccess ? 'alert success' : 'alert';
  el.hidden = false;
}

async function api(path, method = 'GET', data) {
  const res = await fetch(`/api/${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      'X-CSRF-Token': state.session?.csrf || '',
    },
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  const json = await res.json();
  if (!res.ok) {
    const err = new Error(json.error || 'Request failed');
    err.status = res.status;
    err.data = json;
    throw err;
  }
  return json;
}

function run(fn) {
  return async (e) => {
    e?.preventDefault();
    setMessage('');
    try {
      await fn(e);
    } catch (err) {
      setMessage(err.message);
      toast(err.message);
    }
  };
}

/* ============================================================
   White & Crimson Dynamic Badminton Backdrop Canvas
   ============================================================ */
function initShuttleCanvas() {
  const canvas = $('shuttle-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  let width = 0;
  let height = 0;
  const shuttles = [];

  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function seedShuttles() {
    shuttles.length = 0;
    const accents = ['#b91c1c', '#dc2626', '#334155'];
    for (let i = 0; i < 3; i++) {
      shuttles.push({
        x: width * (0.2 + i * 0.25),
        y: height * (0.3 + (i % 2) * 0.25),
        vx: (i % 2 === 0 ? 1 : -1) * (1.8 + i * 0.4),
        vy: -1.8 - i * 0.35,
        color: accents[i % accents.length],
        trail: [],
      });
    }
  }

  function drawCourtLines() {
    ctx.save();
    ctx.strokeStyle = 'rgba(185, 28, 28, 0.06)';
    ctx.lineWidth = 1.4;
    const px = Math.max(40, width * 0.08);
    const py = Math.max(85, height * 0.14);
    const cw = width - px * 2;
    const ch = height - py * 2;
    ctx.strokeRect(px, py, cw, ch);

    ctx.beginPath();
    ctx.setLineDash([6, 6]);
    ctx.strokeStyle = 'rgba(15, 23, 42, 0.07)';
    ctx.moveTo(width / 2, py);
    ctx.lineTo(width / 2, py + ch);
    ctx.stroke();
    ctx.restore();
  }

  function drawShuttle(s) {
    const angle = Math.atan2(s.vy, s.vx);
    if (s.trail.length > 1) {
      ctx.save();
      for (let i = 1; i < s.trail.length; i++) {
        ctx.strokeStyle = `rgba(185, 28, 28, ${(i / s.trail.length) * 0.12})`;
        ctx.lineWidth = (i / s.trail.length) * 2.4;
        ctx.beginPath();
        ctx.moveTo(s.trail[i - 1].x, s.trail[i - 1].y);
        ctx.lineTo(s.trail[i].x, s.trail[i].y);
        ctx.stroke();
      }
      ctx.restore();
    }

    ctx.save();
    ctx.translate(s.x, s.y);
    ctx.rotate(angle);
    ctx.beginPath();
    ctx.moveTo(3, 0);
    ctx.lineTo(-16, -7.5);
    ctx.lineTo(-13, 0);
    ctx.lineTo(-16, 7.5);
    ctx.closePath();
    ctx.fillStyle = s.color;
    ctx.globalAlpha = 0.22;
    ctx.fill();

    ctx.globalAlpha = 0.35;
    ctx.beginPath();
    ctx.arc(5, 0, 3.8, 0, Math.PI * 2);
    ctx.fillStyle = '#0f172a';
    ctx.fill();
    ctx.restore();
  }

  function tick() {
    ctx.clearRect(0, 0, width, height);
    drawCourtLines();

    if (!reducedMotion) {
      const floor = height - 45;
      for (const s of shuttles) {
        s.vy += 0.04;
        s.x += s.vx;
        s.y += s.vy;
        s.trail.push({ x: s.x, y: s.y });
        if (s.trail.length > 14) s.trail.shift();

        if (s.x < 30 || s.x > width - 30) s.vx *= -1;
        if (s.y > floor) {
          s.y = floor;
          s.vy = -Math.max(2.8, Math.abs(s.vy) * 0.9);
        } else if (s.y < 80) {
          s.y = 80;
          s.vy = Math.abs(s.vy) * 0.85;
        }
        drawShuttle(s);
      }
    }
    requestAnimationFrame(tick);
  }

  window.addEventListener('resize', resize);
  resize();
  seedShuttles();
  requestAnimationFrame(tick);
}

/* ============================================================
   Stepper & View Transitions
   ============================================================ */
function setStep(activeStep) {
  $('step-court').hidden = activeStep !== 1;
  $('step-otp').hidden = activeStep !== 2;
  $('step-payment').hidden = activeStep !== 3;

  [1, 2, 3].forEach((n) => {
    const el = $(`step-ind-${n}`);
    el.classList.remove('active', 'done');
    if (n < activeStep) el.classList.add('done');
    else if (n === activeStep) el.classList.add('active');
  });
}

function renderDatePills() {
  const box = $('date-pills');
  box.replaceChildren();
  for (let i = 0; i < 4; i++) {
    const iso = isoDateOffset(i);
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `date-pill ${state.selectedDate === iso ? 'active' : ''}`;
    btn.textContent = i === 0 ? 'Today' : i === 1 ? 'Tomorrow' : formatDate(iso);
    btn.onclick = run(async () => {
      state.selectedDate = iso;
      $('day').value = iso;
      renderDatePills();
      await loadCourts();
    });
    box.append(btn);
  }
}

async function loadCourts() {
  const snap = await api(`overview?date=${encodeURIComponent(state.selectedDate)}`);
  state.dailyBooking = snap.daily_booking || null;

  const limitBanner = $('daily-limit-alert');
  if (state.dailyBooking && state.session?.role === 'student') {
    limitBanner.hidden = false;
    $('daily-limit-text').textContent =
      `Register No. ${state.session.uid} already reserved ${state.dailyBooking.court} on ` +
      `${formatDate(state.dailyBooking.day)} (${state.dailyBooking.start_label} – ${state.dailyBooking.end_label}).`;
    $('limit-view-pass').onclick = () => openPassModal(state.dailyBooking);
    $('limit-cancel-btn').onclick = run(() => cancelBooking(state.dailyBooking.id));
  } else {
    limitBanner.hidden = true;
  }

  const grid = $('courts-grid');
  grid.replaceChildren();

  for (const court of snap.courts) {
    const card = document.createElement('article');
    card.className = 'court-card';

    const openCount = court.slots.filter((s) => !s.booked && !s.expired).length;
    card.innerHTML = `
      <div class="court-head">
        <div>
          <h3>${court.name}</h3>
          <span class="court-sub">${court.surface} • 1 Hour Play</span>
        </div>
        <span class="court-badge">${openCount} / ${court.slots.length} Open</span>
      </div>
    `;

    const list = document.createElement('div');
    list.className = 'slot-list';

    for (const slot of court.slots) {
      const row = document.createElement('div');
      const cls = slot.mine ? 'mine' : slot.booked ? 'booked' : slot.expired ? 'past' : 'available';
      row.className = `slot-row ${cls}`;

      const info = document.createElement('div');
      info.className = 'slot-info';
      info.innerHTML = `
        <strong>${slot.start_label} – ${slot.end_label}</strong>
        <span>1 Hour • ₹${slot.fee}</span>
      `;
      row.append(info);

      if (slot.mine) {
        const tag = document.createElement('span');
        tag.className = 'slot-tag mine';
        tag.textContent = 'Booked by You';
        row.append(tag);
      } else if (slot.booked) {
        const tag = document.createElement('span');
        tag.className = 'slot-tag booked';
        tag.textContent = 'Booked';
        row.append(tag);
      } else if (slot.expired) {
        const tag = document.createElement('span');
        tag.className = 'slot-tag past';
        tag.textContent = 'Closed';
        row.append(tag);
      } else {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'btn btn-primary btn-sm';
        btn.textContent = state.dailyBooking ? '1/Day Limit' : 'Select Court';
        btn.disabled = Boolean(state.dailyBooking);
        btn.onclick = () => selectSlot(slot);
        row.append(btn);
      }

      list.append(row);
    }

    card.append(list);
    grid.append(card);
  }
}

function selectSlot(slot) {
  state.selectedSlot = slot;
  const label = `${slot.court} • ${formatDate(state.selectedDate)} • ${slot.start_label} – ${slot.end_label} (1 Hour) • ₹${slot.fee}`;
  $('selected-slot-banner').innerHTML = `<strong>Selected Slot:</strong> <span>${label}</span>`;

  if (state.session?.uid && state.session?.role === 'student') {
    preparePaymentStep();
    setStep(3);
  } else {
    $('quick-register-form').hidden = true;
    $('otp-verify-form').hidden = true;
    $('demo-sms-note').hidden = true;
    setStep(2);
  }
}

function preparePaymentStep() {
  const s = state.selectedSlot;
  if (!s || !state.session?.uid) return;
  $('payment-summary').innerHTML = `
    <div class="summary-row"><span>College</span><strong>SRKR Engineering College</strong></div>
    <div class="summary-row"><span>Register Number</span><strong>${state.session.uid}</strong></div>
    <div class="summary-row"><span>Student Name</span><strong>${state.session.name || ''}</strong></div>
    <div class="summary-row"><span>Court</span><strong>${s.court}</strong></div>
    <div class="summary-row"><span>Date</span><strong>${formatDate(state.selectedDate)} (${state.selectedDate})</strong></div>
    <div class="summary-row"><span>Play Duration</span><strong>1 Hour (${s.start_label} – ${s.end_label})</strong></div>
    <div class="summary-row summary-total"><span>Total Payable</span><strong>₹${s.fee}</strong></div>
  `;
  $('pay-confirm-btn').textContent = `Pay ₹${s.fee} & Confirm Slot`;
}

/* ============================================================
   Bookings & Pass Modal
   ============================================================ */
function buildQrSvg(seedText) {
  let hash = 2166136261;
  for (let i = 0; i < seedText.length; i++) {
    hash ^= seedText.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  const size = 9;
  const cells = [];
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      const corner = (r < 3 && c < 3) || (r < 3 && c >= size - 3) || (r >= size - 3 && c < 3);
      const bit = corner || (((hash >> ((r * size + c) % 24)) ^ (r * 7 + c * 13)) & 1) === 1;
      if (bit) {
        cells.push(`<rect x="${c * 8 + 4}" y="${r * 8 + 4}" width="6.5" height="6.5" rx="1" fill="#0f172a"/>`);
      }
    }
  }
  return `<svg viewBox="0 0 80 80" width="84" height="84" aria-label="Pass QR code">${cells.join('')}</svg>`;
}

function openPassModal(b) {
  const code = `BK-${String(b.id).padStart(4, '0')}`;
  $('pass-ticket').innerHTML = `
    <div class="pass-header">
      <div>
        <strong>SRKR BADMINTON COURT PASS</strong>
        <div style="font-size:0.78rem;opacity:0.9">${b.court} • 1 Hour Play</div>
      </div>
      <strong>${code}</strong>
    </div>
    <div class="pass-body">
      <div class="pass-grid">
        <div class="pass-field"><small>Register No.</small><strong>${b.owner}</strong></div>
        <div class="pass-field"><small>Date</small><strong>${b.day}</strong></div>
        <div class="pass-field"><small>Time (1 Hour)</small><strong>${b.start_label} – ${b.end_label}</strong></div>
        <div class="pass-field"><small>Payment</small><strong>₹${b.amount} • ${b.payment.toUpperCase()}</strong></div>
        <div class="pass-field"><small>Payment Ref</small><strong>${b.payment_ref || 'VERIFIED'}</strong></div>
        <div class="pass-field"><small>Status</small><strong>${b.status.toUpperCase()}</strong></div>
      </div>
      <div>${buildQrSvg(`${code}-${b.owner}-${b.day}`)}</div>
    </div>
  `;
  $('pass-modal').hidden = false;
}

async function cancelBooking(bid) {
  if (!confirm('Cancel this 1-hour slot?')) return;
  await api(`bookings/${bid}/cancel`, 'POST', {});
  toast('Booking cancelled. You may select another slot.', 'success');
  await refreshAll();
}

async function loadBookings() {
  const sec = $('bookings-section');
  if (!state.session?.uid) {
    sec.hidden = true;
    return;
  }
  sec.hidden = false;

  const isAdmin = state.session.role === 'admin';
  $('admin-search-bar').hidden = !isAdmin;
  $('bookings-title').textContent = isAdmin ? 'All Court 1 & 2 Bookings' : 'My Court Bookings';
  $('bookings-subtitle').textContent = isAdmin
    ? 'Manage student bookings and payment/refund status'
    : `Verified for Register Number ${state.session.uid}`;

  const params = new URLSearchParams();
  if (isAdmin) {
    if ($('admin-search').value.trim()) params.set('q', $('admin-search').value.trim());
    if ($('admin-date-filter').value) params.set('date', $('admin-date-filter').value);
  }

  const bookings = await api(`bookings?${params.toString()}`);
  state.bookings = bookings;

  const list = $('bookings-list');
  list.replaceChildren();

  if (!bookings.length) {
    list.innerHTML = '<div class="muted">No bookings found yet.</div>';
    return;
  }

  for (const b of bookings) {
    const card = document.createElement('article');
    card.className = `booking-card ${b.status}`;
    const code = `BK-${String(b.id).padStart(4, '0')}`;
    card.innerHTML = `
      <div class="bk-top">
        <span class="bk-code">${code} • ${b.owner}</span>
        <span class="status-pill ${b.status}">${b.status}</span>
      </div>
      <strong>${b.court}</strong>
      <div class="muted">${formatDate(b.day)} (${b.day}) • ${b.start_label} – ${b.end_label} (1 Hr)</div>
      <div class="muted">Payment: <strong>₹${b.amount} (${b.payment.replace('_', ' ')})</strong></div>
    `;

    const actions = document.createElement('div');
    actions.className = 'bk-actions';
    if (b.status === 'active') {
      const passBtn = document.createElement('button');
      passBtn.type = 'button';
      passBtn.className = 'btn btn-outline btn-sm';
      passBtn.textContent = 'View Pass';
      passBtn.onclick = () => openPassModal(b);
      actions.append(passBtn);

      const cancelBtn = document.createElement('button');
      cancelBtn.type = 'button';
      cancelBtn.className = 'btn btn-danger btn-sm';
      cancelBtn.textContent = 'Cancel';
      cancelBtn.onclick = run(() => cancelBooking(b.id));
      actions.append(cancelBtn);
    }
    if (isAdmin && b.payment === 'refund_due') {
      const refBtn = document.createElement('button');
      refBtn.type = 'button';
      refBtn.className = 'btn btn-primary btn-sm';
      refBtn.textContent = 'Mark Refunded';
      refBtn.onclick = run(async () => {
        await api(`bookings/${b.id}/payment`, 'POST', { status: 'refunded' });
        toast('Refund marked completed.', 'success');
        await loadBookings();
      });
      actions.append(refBtn);
    }

    if (actions.children.length) card.append(actions);
    list.append(card);
  }
}

/* ============================================================
   Session & Event Wiring
   ============================================================ */
async function refreshAll() {
  state.session = await api('session');
  const loggedIn = Boolean(state.session.uid);
  $('identity-chip').hidden = !loggedIn;
  $('logout').hidden = !loggedIn;
  $('check-booking-btn').hidden = loggedIn;

  if (loggedIn) {
    $('identity').textContent =
      state.session.role === 'admin'
        ? `${state.session.uid} (Admin)`
        : `${state.session.uid} • ${state.session.phone || ''}`;
  }

  await loadCourts();
  await loadBookings();
}

function wireEvents() {
  const today = isoDateOffset(0);
  state.selectedDate = today;
  $('day').value = today;
  $('day').min = today;
  $('day').max = isoDateOffset(14);
  renderDatePills();

  $('day').onchange = run(async () => {
    state.selectedDate = $('day').value || today;
    renderDatePills();
    await loadCourts();
  });

  ['reg-number', 'lookup-id', 'admin-id'].forEach((id) => {
    $(id).addEventListener('input', (e) => {
      e.target.value = e.target.value.toUpperCase();
    });
  });

  $('back-to-courts').onclick = () => setStep(1);
  $('pay-back-btn').onclick = () => setStep(1);

  // Send OTP (Step 2)
  async function requestOtpFor(sid) {
    const res = await api('otp/send', 'POST', { id: sid, date: state.selectedDate });
    state.pendingRegId = res.id;
    $('quick-register-form').hidden = true;
    $('otp-verify-form').hidden = false;
    $('otp-sent-info').textContent = `OTP sent to linked mobile ${res.masked_phone} (${res.name})`;
    if (res.demo_otp) {
      $('demo-sms-note').hidden = false;
      $('demo-sms-note').textContent = `SMS Preview (${res.masked_phone}): Your SRKR Badminton OTP is ${res.demo_otp}`;
    }
    toast(`OTP sent to ${res.masked_phone}`, 'success');
  }

  $('otp-send-form').onsubmit = run(async () => {
    const sid = $('reg-number').value.trim().toUpperCase();
    try {
      await requestOtpFor(sid);
    } catch (err) {
      if (err.data?.needs_registration) {
        state.pendingRegId = sid;
        $('quick-register-form').hidden = false;
        $('otp-verify-form').hidden = true;
      }
      throw err;
    }
  });

  $('quick-register-form').onsubmit = run(async () => {
    const sid = $('reg-number').value.trim().toUpperCase();
    await api('register', 'POST', {
      id: sid,
      name: $('new-reg-name').value.trim(),
      phone: $('new-reg-phone').value.trim(),
    });
    await requestOtpFor(sid);
  });

  $('resend-otp-btn').onclick = run(async () => {
    if (state.pendingRegId) await requestOtpFor(state.pendingRegId);
  });

  $('otp-verify-form').onsubmit = run(async () => {
    await api('otp/verify', 'POST', {
      id: state.pendingRegId || $('reg-number').value.trim().toUpperCase(),
      otp: $('otp-code').value.trim(),
    });
    $('otp-code').value = '';
    toast('Mobile OTP verified!', 'success');
    await refreshAll();
    if (state.dailyBooking) {
      setStep(1);
      return;
    }
    preparePaymentStep();
    setStep(3);
  });

  // Payment & Confirm (Step 3)
  $('payment-form').onsubmit = run(async (e) => {
    const fd = new FormData(e.target);
    const res = await api('bookings', 'POST', {
      slot_id: state.selectedSlot.id,
      date: state.selectedDate,
      payment_method: fd.get('payment_method') || 'UPI',
    });
    toast('Payment successful! 1-hour slot confirmed.', 'success');
    state.selectedSlot = null;
    setStep(1);
    await refreshAll();
    if (res.booking) openPassModal(res.booking);
  });

  // Returning student "My Booking" OTP lookup modal
  $('check-booking-btn').onclick = () => {
    $('lookup-verify-form').hidden = true;
    $('lookup-sms-note').hidden = true;
    $('lookup-modal').hidden = false;
  };

  $('lookup-send-form').onsubmit = run(async () => {
    const sid = $('lookup-id').value.trim().toUpperCase();
    const res = await api('otp/send', 'POST', { id: sid });
    state.lookupRegId = res.id;
    $('lookup-verify-form').hidden = false;
    if (res.demo_otp) {
      $('lookup-sms-note').hidden = false;
      $('lookup-sms-note').textContent = `SMS Preview (${res.masked_phone}): Your SRKR OTP is ${res.demo_otp}`;
    }
  });

  $('lookup-verify-form').onsubmit = run(async () => {
    await api('otp/verify', 'POST', {
      id: state.lookupRegId,
      otp: $('lookup-otp').value.trim(),
    });
    $('lookup-modal').hidden = true;
    $('lookup-otp').value = '';
    toast('Verified. Showing your bookings.', 'success');
    await refreshAll();
  });

  // Admin modal
  $('admin-open-btn').onclick = () => {
    $('admin-modal').hidden = false;
  };
  $('admin-login-form').onsubmit = run(async (e) => {
    const payload = Object.fromEntries(new FormData(e.target));
    await api('login', 'POST', payload);
    $('admin-modal').hidden = true;
    e.target.reset();
    toast('Signed in as Admin.', 'success');
    await refreshAll();
  });

  $('admin-search').addEventListener('input', run(loadBookings));
  $('admin-date-filter').addEventListener('change', run(loadBookings));

  $('logout').onclick = run(async () => {
    await api('logout', 'POST', {});
    state.selectedSlot = null;
    setStep(1);
    toast('Signed out.', 'info');
    await refreshAll();
  });

  $('print-pass-btn').onclick = () => window.print();

  document.querySelectorAll('[data-close]').forEach((btn) => {
    btn.onclick = () => {
      $(btn.dataset.close).hidden = true;
    };
  });
}

initShuttleCanvas();
wireEvents();
setStep(1);
run(refreshAll)();
