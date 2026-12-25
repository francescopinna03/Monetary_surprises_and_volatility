import unittest
import numpy as np
from scipy.integrate import quad
from confirmation_analysis import announcement_component as ac


def by_quadrature(p, x, y, s, v):
    alpha, beta, gamma, sigma, tau = p[0], p[1], p[2], np.exp(p[3]), np.exp(p[5])
    share = 1/(1+np.exp(-p[4])); centre = alpha+gamma*s
    f = lambda j: (np.exp(-abs(j)/tau)/(2*tau)*np.exp(-.5*(x-j)**2/v)/np.sqrt(2*np.pi*v)
                   * np.exp(-.5*((y-centre-beta*abs(j))/sigma)**2)/(sigma*np.sqrt(2*np.pi)))
    lo, hi = min(x, 0.)-12*np.sqrt(v)-40*tau, max(x, 0.)+12*np.sqrt(v)+40*tau
    points = quad(f, lo, 0., limit=400, epsabs=0, epsrel=1e-12, points=[min(x, -1e-9)])[0]+quad(f, 0., hi, limit=400, epsabs=0, epsrel=1e-12, points=[max(x, 1e-9)])[0]
    atom = np.exp(-.5*x*x/v)/np.sqrt(2*np.pi*v)*np.exp(-.5*((y-centre)/sigma)**2)/(sigma*np.sqrt(2*np.pi))
    return np.log(share*atom+(1-share)*points)


class Component(unittest.TestCase):
    def test_closed_form_equals_quadrature(self):
        rng = np.random.default_rng(606)
        for _ in range(60):
            p = np.array([rng.normal(), rng.normal(0, .4), rng.normal(0, .3), rng.normal(0, .4), rng.normal(0, 1.5), rng.normal(0, 1.)])
            x, y, s, v = rng.normal(0, 4), rng.normal(0, 1.5), rng.normal(), float(np.exp(rng.normal()))
            closed = float(ac.log_terms(p, np.array([x]), np.array([y]), np.array([s]), np.array([v]))[0])
            self.assertAlmostEqual(closed, by_quadrature(p, x, y, s, v), places=7)

    def test_response_is_recovered_and_absent_when_absent(self):
        rng = np.random.default_rng(1); n = 1500
        j = np.where(rng.random(n) < .3, 0., 5*rng.laplace(size=n)); s = rng.normal(size=n)
        x = j+rng.normal(size=n)
        for beta in (0., .1):
            r = ac.component_response(x, .5+beta*np.abs(j)+.2*s+.6*rng.normal(size=n), s, 1.)
            self.assertLess(abs(r['beta']-beta), .015); self.assertLess(abs(r['share_without_component']-.3), .08)
            self.assertEqual(r['p_chi2'] < .001, beta > 0)


if __name__ == '__main__':
    unittest.main()
