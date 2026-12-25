import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, log_ndtr
from scipy.stats import chi2

LOG_2PI = np.log(2*np.pi)
NAMES = ['alpha', 'beta', 'gamma', 'log_sigma', 'logit_share', 'log_tau']


def log_half_line(x, y, centre, beta, sigma, tau, v):
    a = 1/v+beta*beta/(sigma*sigma)
    b = x/v+beta*(y-centre)/(sigma*sigma)-1/tau
    c = x*x/v+(y-centre)**2/(sigma*sigma)
    return (-np.log(2*tau)-LOG_2PI-.5*np.log(v)-np.log(sigma)+.5*(LOG_2PI-np.log(a))-.5*(c-b*b/a)+log_ndtr(b/np.sqrt(a)))


def log_terms(p, x, y, s, v):
    alpha, beta, gamma = p[0], p[1], p[2]
    sigma, tau = np.exp(p[3]), np.exp(p[5])
    centre = alpha+gamma*s
    atom = -LOG_2PI-.5*np.log(v)-np.log(sigma)-.5*x*x/v-.5*((y-centre)/sigma)**2
    jump = np.logaddexp(log_half_line(x, y, centre, beta, sigma, tau, v), log_half_line(-x, y, centre, beta, sigma, tau, v))
    return np.logaddexp(-np.logaddexp(0., -p[4])+atom, -np.logaddexp(0., p[4])+jump)


def fit(x, y, s, v, beta=None, starts=(), bound=12.):
    free = [k for k in range(6) if not (k == 1 and beta is not None)]

    def full(q):
        p = np.zeros(6); p[free] = q
        if beta is not None:
            p[1] = beta
        return p

    scale = max(float(np.std(x)), 1e-3)
    grid = [np.array([float(np.mean(y)), b0, 0., np.log(max(float(np.std(y)), 1e-3)), share, np.log(t0)])
            for b0 in (0., .5/scale) for t0 in (.5*scale, 2*scale) for share in (-1., 1.)]+[np.asarray(q, float) for q in starts]
    best = None
    for p0 in grid:
        r = minimize(lambda q: float(-np.sum(log_terms(full(q), x, y, s, v))), p0[free], method='L-BFGS-B', bounds=[(-bound, bound)]*len(free))
        if best is None or r.fun < best[1]:
            best = (full(r.x), float(r.fun), bool(r.success))
    return best


def component_response(x, y, s, v, bound=12.):
    x, y, s = [np.asarray(q, float) for q in (x, y, s)]
    v = np.broadcast_to(np.asarray(v, float), x.shape)
    p0, n0, ok0 = fit(x, y, s, v, beta=0., bound=bound)
    p1, n1, ok1 = fit(x, y, s, v, starts=[p0], bound=bound)
    ratio = 2*(n0-n1)
    return dict(beta=float(p1[1]), likelihood_ratio=float(ratio), p_chi2=float(chi2.sf(max(ratio, 0.), 1)), share_without_component=float(expit(p1[4])),
                component_scale=float(np.exp(p1[5])), residual_sd=float(np.exp(p1[3])), converged=bool(ok0 and ok1),
                on_bound=' '.join(NAMES[k] for k in range(6) if abs(p1[k]) > bound-1e-3))
