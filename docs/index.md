# IBR-FaultScreen

Fault-scenario screening for grids with inverter-based resources (solar, wind, battery storage).

![Network map: the share of RISKY faults grows as IBRs replace synchronous machines](images/network-map.gif)

- **[Build your own grid](demo/#explore)**: pick IBRs, fault type (three-phase or
  single-line-to-ground), fault bus, clearing time and line trip; all 258,048 combinations
  simulated in advance. Then try the **[quiz](demo/#quiz)**.
- **[Interactive dashboard](demo/)**: 20,000 simulated faults on the IEEE 39-bus system
  (generic IBR models, illustrative limits). Filter, zoom the map, look up any bus or scenario,
  see ride-through exposure by band, replay the trajectories with the equal-area view. The
  **[printable report](demo/report/)** has the same results as one document.
- **[Run real simulations in Google Colab](https://colab.research.google.com/github/ishaibu/ibr-faultscreen/blob/main/examples/colab_quickstart.ipynb)**: free, nothing to install.
- **[Design specification](design-spec)**, **[verification record](verification)** and
  **[glossary](glossary)**
- **[Source code, installation and documentation](https://github.com/ishaibu/ibr-faultscreen)**:
  `pip install ibr-faultscreen`
- **Cite:** software [doi.org/10.5281/zenodo.23290219](https://doi.org/10.5281/zenodo.23290219) ·
  dataset [doi.org/10.5281/zenodo.23290449](https://doi.org/10.5281/zenodo.23290449)

Screening only: results do not replace interconnection studies.
