"""
Loading shadow4 json files into the shadow4 widgets (syned-gui-2 loader, syned_gui.json_loading.json_to_canvas).

Each case: a shadow4 object (read back from its json) -> widget (populate_from_syned) -> object rebuilt by the
widget, compared (populate_widget() returns the differences as notes).
"""
import numpy
import pytest

from syned.beamline.element_coordinates import ElementCoordinates
from syned.beamline.shape import Rectangle, Ellipse, Circle
from syned.util.json_tools import load_from_json_text

from shadow4.beamline.s4_beamline import S4Beamline
from shadow4.beamline.s4_beamline_element_movements import S4BeamlineElementMovements
from shadow4.sources.s4_electron_beam import S4ElectronBeam

from syned_gui.json_loading.json_to_canvas import discover_widget_mappings, build_canvas, populate_widget

from conftest import make_widget

SHADOW4_PACKAGES = ["orangecontrib.shadow4.widgets.sources", "orangecontrib.shadow4.widgets.optics"]


@pytest.fixture(scope="module")
def mappings():
    return discover_widget_mappings(SHADOW4_PACKAGES)


def electron_beam(dispersion=False):
    beam = S4ElectronBeam(energy_in_GeV=6.0, energy_spread=0.001, current=0.2)
    beam.set_sigmas_all(sigma_x=30e-6, sigma_y=5e-6, sigma_xp=4e-6, sigma_yp=2e-6)
    if dispersion: beam.set_dispersion_all(0.01, 0.001, 0.0, 0.0)
    return beam

# ------------------------------------------------------------------------------------------------
# sources
# ------------------------------------------------------------------------------------------------

def bending_magnet():
    from shadow4.sources.bending_magnet.s4_bending_magnet import S4BendingMagnet
    from shadow4.sources.bending_magnet.s4_bending_magnet_light_source import S4BendingMagnetLightSource
    radius = S4BendingMagnet.calculate_magnetic_radius(0.8, 6.0)
    return S4BendingMagnetLightSource(name="BM", electron_beam=electron_beam(), nrays=1000, seed=1234,
                                      magnetic_structure=S4BendingMagnet(radius=radius, magnetic_field=0.8,
                                                                         length=abs(radius) * 0.001,
                                                                         emin=8000.0, emax=8100.0, ng_e=5, flag_emittance=1))

def undulator():
    from shadow4.sources.undulator.s4_undulator import S4Undulator
    from shadow4.sources.undulator.s4_undulator_light_source import S4UndulatorLightSource
    return S4UndulatorLightSource(name="U18", electron_beam=electron_beam(), nrays=1000, seed=5,
                                  magnetic_structure=S4Undulator(K_vertical=1.2, period_length=0.018, number_of_periods=111,
                                                                 emin=9000.0, emax=9100.0, ng_e=3, maxangle=2e-5,
                                                                 code_undul_phot="srw", flag_size=1, distance=50.0,
                                                                 flag_emittance=1))

def undulator_gaussian():
    from shadow4.sources.undulator.s4_undulator_gaussian import S4UndulatorGaussian
    from shadow4.sources.undulator.s4_undulator_gaussian_light_source import S4UndulatorGaussianLightSource
    return S4UndulatorGaussianLightSource(name="UG", electron_beam=electron_beam(dispersion=True), nrays=1000, seed=7,
                                          magnetic_structure=S4UndulatorGaussian(period_length=0.02, number_of_periods=100,
                                                                                 photon_energy=10000.0, delta_e=10.0,
                                                                                 flag_energy_spread=1, harmonic_number=3, flag_emittance=1,
                                                                                 flux_central_cone=2e13))

def wiggler(periodic=True):
    from shadow4.sources.wiggler.s4_wiggler import S4Wiggler
    from shadow4.sources.wiggler.s4_wiggler_light_source import S4WigglerLightSource
    if periodic: w = S4Wiggler(magnetic_field_periodic=1, K_vertical=12.0, period_length=0.15, number_of_periods=10,
                               emin=10000.0, emax=10100.0, ng_e=11, ng_j=201, flag_emittance=1)
    else:        w = S4Wiggler(magnetic_field_periodic=0, file_with_magnetic_field="field.b",
                               emin=5000.0, emax=5000.0, ng_e=1, flag_emittance=0,
                               shift_x_flag=4, shift_betax_flag=4)
    beam = electron_beam() if periodic else S4ElectronBeam(energy_in_GeV=6.0, energy_spread=0.001, current=0.2)
    return S4WigglerLightSource(name="W", electron_beam=beam, nrays=1000, seed=11, magnetic_structure=w)

def geometrical(**kwargs):
    from shadow4.sources.source_geometrical.source_geometrical import SourceGeometrical
    source = SourceGeometrical(name="GEO", nrays=800, seed=11223)
    spatial, angular, energy, depth = kwargs.get("spatial", "ellipse"), kwargs.get("angular", "uniform"), \
                                      kwargs.get("energy", "gaussian"), kwargs.get("depth", "gaussian")
    if   spatial == "ellipse":   source.set_spatial_type_ellipse(width=2e-5, height=1e-5)
    elif spatial == "rectangle": source.set_spatial_type_rectangle(width=2e-5, height=1e-5)
    elif spatial == "gaussian":  source.set_spatial_type_gaussian(sigma_h=2e-5, sigma_v=1e-5)
    else:                        source.set_spatial_type_point()
    if   angular == "uniform":  source.set_angular_distribution_uniform(hdiv1=-1e-5, hdiv2=2e-5, vdiv1=-5e-6, vdiv2=5e-6)
    elif angular == "flat":     source.set_angular_distribution_flat(hdiv1=-1e-5, hdiv2=2e-5, vdiv1=-5e-6, vdiv2=5e-6)
    elif angular == "gaussian": source.set_angular_distribution_gaussian(sigdix=1e-5, sigdiz=5e-6)
    else:                       source.set_angular_distribution_cone(cone_max=2e-3, cone_min=1e-3)
    if   energy == "gaussian":  source.set_energy_distribution_gaussian(center=9000.0, sigma=5.0, unit="eV")
    elif energy == "lines":     source.set_energy_distribution_relativeintensities(values=[1.0, 1.1, 1.2], weights=[1.0, 2.0, 0.5], unit="A")
    elif energy == "uniform":   source.set_energy_distribution_uniform(value_min=8000.0, value_max=8100.0, unit="eV")
    else:                       source.set_energy_distribution_singleline(7000.0, unit="eV")
    if   depth == "gaussian":   source.set_depth_distribution_gaussian(1e-3)
    elif depth == "uniform":    source.set_depth_distribution_uniform(2e-3)
    else:                       source.set_depth_distribution_off()
    source.set_polarization(polarization_degree=0.7, phase_diff=0.3, coherent_beam=1)
    return source

def grid(cartesian=True):
    from shadow4.sources.source_geometrical.source_grid_cartesian import SourceGridCartesian
    from shadow4.sources.source_geometrical.source_grid_polar import SourceGridPolar
    if cartesian: return SourceGridCartesian(real_space_width=[1e-4, 0.0, 2e-4], real_space_center=[1e-5, 0.0, 0.0],
                                             direction_space_width=[1e-5, 2e-5], real_space_points=[5, 1, 4],
                                             direction_space_points=[2, 3], name="GC", wavelength=2e-10, polarization_degree=0.8)
    return SourceGridPolar(real_space_width=[1e-4, 0.0, 2e-4], direction_space_width=[1e-5, 2e-5], real_space_points=[5, 8],
                           direction_space_points=[2, 3], name="GP", wavelength=2e-10, polarization_degree=0.8)

SOURCES = {
    "geometrical":        geometrical,
    "geometrical_2":      lambda: geometrical(spatial="rectangle", angular="flat", energy="lines", depth="uniform"),
    "geometrical_3":      lambda: geometrical(spatial="gaussian", angular="gaussian", energy="uniform", depth="off"),
    "geometrical_4":      lambda: geometrical(spatial="point", angular="cone", energy="single", depth="off"),
    "grid_cartesian":     grid,
    "grid_polar":         lambda: grid(cartesian=False),
    "bending_magnet":     bending_magnet,
    "undulator":          undulator,
    "undulator_gaussian": undulator_gaussian,
    "wiggler":            wiggler,
    "wiggler_file":       lambda: wiggler(periodic=False),
}

# ------------------------------------------------------------------------------------------------
# optical elements
# ------------------------------------------------------------------------------------------------

def mirror_coordinates(): return ElementCoordinates(p=10.0, q=5.0, angle_radial=numpy.radians(89.8),
                                                    angle_azimuthal=numpy.radians(90.0), angle_radial_out=numpy.radians(89.8))

def mirror(shape, **kwargs):
    import importlib
    module = importlib.import_module("shadow4.beamline.optical_elements.mirrors.s4_%s_mirror" % shape.lower())
    oe  = getattr(module, "S4%sMirror" % shape)(name="M1", boundary_shape=Rectangle(-0.01, 0.01, -0.2, 0.2),
                                                 f_reflec=1, f_refl=6, coating_material="Rh", coating_density=12.4, **kwargs)
    element = getattr(module, "S4%sMirrorElement" % shape)(optical_element=oe, coordinates=mirror_coordinates())
    return element

def screen(**kwargs):
    from shadow4.beamline.optical_elements.absorbers.s4_screen import S4Screen, S4ScreenElement
    return S4ScreenElement(optical_element=S4Screen(name="S1", **kwargs),
                           coordinates=ElementCoordinates(p=3.0, q=0.0, angle_radial=0.0, angle_radial_out=numpy.pi))

def empty():
    from shadow4.beamline.optical_elements.ideal_elements.s4_empty import S4Empty, S4EmptyElement
    return S4EmptyElement(optical_element=S4Empty(name="E1"),
                          coordinates=ElementCoordinates(p=1.0, q=2.0, angle_radial=numpy.radians(30.0),
                                                         angle_azimuthal=numpy.radians(12.0), angle_radial_out=numpy.radians(40.0)))

def with_movements(element):
    element.set_movements(S4BeamlineElementMovements(f_move=1, offset_x=1e-4, rotation_y=2e-5))
    return element

import importlib, os, tempfile
import h5py

OE = "shadow4.beamline.optical_elements."
BOX = Rectangle(-5e-3, 5e-3, -0.1, 0.1)
CRYSTAL = dict(material="Si", miller_index_h=1, miller_index_k=1, miller_index_l=1, asymmetry_angle=0.0, thickness=0.010,
               f_central=True, f_phot_cent=0, phot_cent=8000.0, f_bragg_a=False, f_ext=0, material_constants_library_flag=1)
MOSAIC = dict(material="Graphite", miller_index_h=0, miller_index_k=0, miller_index_l=2, thickness=0.002, f_central=True,
              f_phot_cent=0, phot_cent=8000.0, material_constants_library_flag=1, mosaicity_fwhm_deg=0.3)
MULTILAYER = dict(f_refl=5, structure="[B,W]x30+Si", period=30.0, Gamma=0.4)
GRATING = dict(ruling=600000.0, ruling_coeff_linear=1.0, ruling_coeff_quadratic=0.5, order=-1, f_ruling=1)
FOCUS = dict(surface_calculation=0, p_focus=10.0, q_focus=5.0, grazing_angle=0.02)

MESH_FILE = os.path.join(tempfile.mkdtemp(prefix="oasys2_shadow4_json_"), "mesh.h5")
with h5py.File(MESH_FILE, "w") as f:
    _x, _y = numpy.linspace(-5e-3, 5e-3, 21), numpy.linspace(-0.1, 0.1, 41)
    f["/surface_file/X"], f["/surface_file/Y"] = _x, _y
    f["/surface_file/Z"] = 1e-8 * numpy.outer(numpy.cos(_y / 0.05), numpy.cos(_x / 0.01))  # (ny, nx)

def oe_class(path):
    module, name = path.rsplit(".", 1)
    return getattr(importlib.import_module(OE + module), name)

def make_element(optical_element, coordinates):
    module = importlib.import_module(type(optical_element).__module__)
    return getattr(module, type(optical_element).__name__ + "Element")(optical_element=optical_element, coordinates=coordinates)

def reflecting(grazing=0.02, p=10.0, q=5.0):
    angle = numpy.pi / 2 - grazing
    return ElementCoordinates(p=p, q=q, angle_radial=angle, angle_azimuthal=0.0, angle_radial_out=angle)

def normal(p=10.0, q=1.0): return ElementCoordinates(p=p, q=q, angle_radial=0.0, angle_azimuthal=0.0, angle_radial_out=numpy.pi)

def surface(family, shape, arguments, coordinates, **kw):
    folder = {"Mirror": "mirrors", "Grating": "gratings", "Crystal": "crystals", "Multilayer": "multilayers",
              "MosaicCrystal": "mosaic_crystals"}[family]
    snake = {"MosaicCrystal": "mosaic_crystal"}.get(family, family.lower())
    cls = oe_class("%s.s4_%s_%s.S4%s%s" % (folder, shape.lower(), snake, shape, family))
    return make_element(cls(name=family[:2], **arguments, **kw), coordinates)

def mirror_with_mesh():
    from shadow4.beamline.optical_elements.mirrors.s4_plane_mirror import S4PlaneMirror
    from shadow4.beamline.optical_elements.mirrors.s4_numerical_mesh_mirror import S4NumericalMeshMirror
    from shadow4.beamline.optical_elements.mirrors.s4_additional_numerical_mesh_mirror import S4AdditionalNumericalMeshMirror
    ideal = S4PlaneMirror(name="M2", boundary_shape=BOX, f_reflec=0)
    oe = S4AdditionalNumericalMeshMirror(name="M2", ideal_mirror=ideal,
                                         numerical_mesh_mirror=S4NumericalMeshMirror(surface_data_file=MESH_FILE, boundary_shape=None))
    return make_element(oe, reflecting())

ELEMENTS = {
    "mirror_mesh":        mirror_with_mesh,
    "grating_plane":      lambda: surface("Grating", "Plane", GRATING, reflecting(), boundary_shape=BOX),
    "grating_sphere":     lambda: surface("Grating", "Sphere", GRATING, reflecting(), radius=250.0, is_cylinder=1, convexity=0),
    "grating_toroid":     lambda: surface("Grating", "Toroid", GRATING, reflecting(), min_radius=0.3, maj_radius=300.0),
    "multilayer_plane":   lambda: surface("Multilayer", "Plane", MULTILAYER, reflecting(), boundary_shape=BOX),
    "multilayer_ellipsoid": lambda: surface("Multilayer", "Ellipsoid", MULTILAYER, reflecting(), is_cylinder=1, **FOCUS),
    "crystal_plane":      lambda: surface("Crystal", "Plane", CRYSTAL, ElementCoordinates(p=10.0, q=2.0)),
    "crystal_sphere":     lambda: surface("Crystal", "Sphere", CRYSTAL, ElementCoordinates(p=10.0, q=2.0), radius=50.0, is_cylinder=1),
    "crystal_dabax":      lambda: surface("Crystal", "Plane", CRYSTAL, ElementCoordinates(p=10.0, q=2.0),
                                          dabax=importlib.import_module("dabax.dabax_xraylib").DabaxXraylib(file_f0="f0_xop.dat")),
    "phase_plate":        lambda: make_element(oe_class("phase_plate_crystals.s4_plane_phase_plate_crystal.S4PlanePhasePlateCrystal")(
                              name="PP", material="Diamond", miller_index_h=1, miller_index_k=1, miller_index_l=1, thickness=1e-4,
                              f_central=True, phot_cent=8000.0, f_detune=1, detune_angle=2e-5, material_constants_library_flag=1),
                              ElementCoordinates(p=10.0, q=2.0)),
    "mosaic_plane":       lambda: surface("MosaicCrystal", "Plane", MOSAIC, ElementCoordinates(p=10.0, q=2.0)),
    "interface":          lambda: make_element(oe_class("refractors.s4_conic_interface.S4ConicInterface")(
                              name="IF", boundary_shape=Ellipse(-1e-3, 1e-3, -1e-3, 1e-3), material_object="vacuum", material_image="Be",
                              f_r_ind=0, r_ind_obj=1.0, r_ind_ima=1 - 5e-6, r_attenuation_obj=0.0, r_attenuation_ima=10.0,
                              conic_coefficients=[1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -2e-3, 0.0]), normal()),
    "lens":               lambda: make_element(oe_class("refractors.s4_lens.S4Lens")(
                              name="LENS", boundary_shape=Ellipse(-5e-4, 5e-4, -3e-4, 3e-4), thickness=3e-5, surface_shape=1,
                              convex_to_the_beam=0, cylinder_angle=1, ri_calculation_mode=3, material="Be", density=1.85,
                              radius=2e-4), normal()),
    "crl":                lambda: make_element(oe_class("refractors.s4_crl.S4CRL")(
                              name="CRL", n_lens=5, piling_thickness=2e-3, boundary_shape=Circle(5e-4),
                              thickness=3e-5, surface_shape=2, ri_calculation_mode=0, refraction_index=1 - 5e-6,
                              attenuation_coefficient=50.0, radius=2e-4), normal()),
    "ideal_lens":         lambda: make_element(oe_class("ideal_elements.s4_ideal_lens.S4IdealLens")(name="IL", focal_x=5.0, focal_y=7.0), normal()),
    "super_ideal_lens":   lambda: make_element(oe_class("ideal_elements.s4_ideal_lens.S4SuperIdealLens")(
                              name="SIL", focal_p_x=1.0, focal_p_y=2.0, focal_q_x=3.0, focal_q_y=4.0), normal()),
    "ideal_fzp":          lambda: make_element(oe_class("ideal_elements.s4_ideal_fzp.S4IdealFZP")(
                              name="FZP", focusing_direction=3, focal=0.5, nominal_wavelength=1.55e-10, diameter=2e-4), normal()),
    "phase_deflector":    lambda: make_element(oe_class("phase_deflectors.s4_numerical_mesh_phase_deflector.S4NumericalMeshPhaseDeflector")(
                              name="PD", boundary_shape=Rectangle(-1e-3, 1e-3, -2e-3, 2e-3), surface_data_file=MESH_FILE,
                              material="Be", density=1.85, ri_calculation_mode=3, thickness_scaling=2.0), normal()),
    "beam_movement":      lambda: make_element(oe_class("ideal_elements.s4_beam_movement.S4BeamMovement")(
                              name="MV", apply_flag=1, translation_x=1e-6, translation_y=0.0, translation_z=2e-6,
                              rotation_x=1e-5, rotation_y=0.0, rotation_z=-1e-5), normal(p=0.0, q=0.0)),

    "mirror_plane":       lambda: mirror("Plane"),
    "mirror_sphere_int":  lambda: mirror("Sphere", surface_calculation=0, p_focus=10.0, q_focus=5.0, grazing_angle=numpy.radians(0.2)),
    "mirror_sphere_ext":  lambda: mirror("Sphere", surface_calculation=1, radius=300.0, is_cylinder=1, cylinder_direction=1, convexity=1,
                                         p_focus=20.0, q_focus=3.0, grazing_angle=0.004),
    "mirror_ellipsoid":   lambda: mirror("Ellipsoid", surface_calculation=0, p_focus=10.0, q_focus=5.0, grazing_angle=numpy.radians(0.2)),
    "mirror_hyperboloid": lambda: mirror("Hyperboloid", surface_calculation=0, p_focus=10.0, q_focus=2.0, grazing_angle=numpy.radians(0.2)),
    "mirror_paraboloid":  lambda: mirror("Paraboloid", surface_calculation=0, at_infinity=1, p_focus=10.0, q_focus=5.0, grazing_angle=numpy.radians(0.2)),
    "mirror_toroid":      lambda: mirror("Toroid", surface_calculation=1, min_radius=0.1, maj_radius=1000.0, f_torus=0),
    "mirror_conic":       lambda: mirror("Conic", conic_coefficients=[1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0, 0.0]),
    "mirror_movements":   lambda: with_movements(mirror("Plane")),
    "slit":               lambda: screen(boundary_shape=Rectangle(-1e-3, 2e-3, -0.5e-3, 0.5e-3)),
    "beam_stopper":       lambda: screen(boundary_shape=Ellipse(-1e-3, 1e-3, -2e-3, 2e-3), i_stop=1),
    "filter":             lambda: screen(i_abs=3, thick=1e-5, material="Be", density=1.85),
    "screen":             lambda: screen(),
    "empty":              empty,
}

def from_json(obj):
    """The object as read from its json file."""
    return load_from_json_text(obj.to_json())

def notes_after_loading(mappings, obj, light_source=False):
    mapping = mappings.find(obj if light_source else obj.get_optical_element(), light_source=light_source)
    assert mapping is not None, "no widget for %s" % type(obj).__name__
    title = obj.get_name() if light_source else obj.get_optical_element().get_name()
    widget = make_widget(mapping.widget_name, title=title)
    return mapping, populate_widget(widget, obj)


def test_source_zero_emittance(mappings):
    """flag_emittance=0: the widget uses 'Zero emittance', the beam sizes of the file are not kept (explained)."""
    mapping, notes = notes_after_loading(mappings, from_json(bending_magnet_without_emittance()), light_source=True)
    assert any("flag_emittance=0" in note for note in notes), notes
    assert all("flag_emittance=0" in note or "electron_beam.moment_" in note for note in notes), notes

def bending_magnet_without_emittance():
    light_source = bending_magnet()
    light_source.get_magnetic_structure()._FLAG_EMITTANCE = 0
    return light_source

def test_discovery(mappings):
    assert not mappings.problems, mappings.problems

@pytest.mark.parametrize("name", list(SOURCES))
def test_source(mappings, name):
    mapping, notes = notes_after_loading(mappings, from_json(SOURCES[name]()), light_source=True)
    assert notes == [], notes

@pytest.mark.parametrize("name", list(ELEMENTS))
def test_element(mappings, name):
    mapping, notes = notes_after_loading(mappings, from_json(ELEMENTS[name]()))
    assert mapping.link_channel == "Shadow Data"
    assert notes == [], notes


# ------------------------------------------------------------------------------------------------
# a beamline loaded in a canvas (fake) traces the same beam as shadow4 directly
# ------------------------------------------------------------------------------------------------

def a_beamline():
    beamline = S4Beamline(light_source=geometrical())
    for element in (mirror("Sphere", surface_calculation=0, p_focus=10.0, q_focus=5.0, grazing_angle=numpy.radians(0.2)),
                    screen(boundary_shape=Rectangle(-2e-5, 3e-5, -1e-5, 1e-5)),
                    ELEMENTS["crystal_plane"](),
                    ELEMENTS["lens"](),
                    with_movements(mirror("Plane"))):
        beamline.append_beamline_element(element)
    return beamline

def trace(light_source, elements):
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        beam = light_source.get_beam()
        for element in elements:
            element.set_input_beam(beam)
            beam, _ = element.trace_beam()
    return beam

def test_canvas_traces_same_beam(mappings):
    beamline = from_json(a_beamline())
    nodes = []
    def create_node(widget_name, title, position):
        nodes.append(make_widget(widget_name, title=title))
        return nodes[-1]
    links = []
    created, report = build_canvas(beamline, create_node, lambda node: node,
                                   lambda a, ca, b, cb: links.append((ca, cb)), mappings=mappings)
    assert report == [], report
    assert len(created) == 1 + len(beamline.get_beamline_elements())
    assert links == [("Shadow Data", "Shadow Data")] * len(beamline.get_beamline_elements())

    expected = trace(beamline.get_light_source(), beamline.get_beamline_elements())
    obtained = trace(created[0].get_light_source(), [widget.get_beamline_element() for widget in created[1:]])
    assert numpy.allclose(expected.rays, obtained.rays, rtol=1e-9, atol=1e-12)  # angles go through degrees in the widgets


# ------------------------------------------------------------------------------------------------
# Shadow4 Beamline File Writer
# ------------------------------------------------------------------------------------------------

def traced_beamline():
    """A beamline as it arrives with the Shadow Data: the elements with their input beams."""
    import contextlib, io
    beamline = a_beamline()
    with contextlib.redirect_stdout(io.StringIO()):
        beam = beamline.get_light_source().get_beam()
        for element in beamline.get_beamline_elements():
            element.set_input_beam(beam)
            beam, _ = element.trace_beam()
    return beamline, beam

@pytest.mark.parametrize("plain_syned", [0, 1])
def test_beamline_file_writer(tmp_path, plain_syned):
    from syned.util.json_tools import load_from_json_file
    from orangecontrib.shadow4.util.shadow4_objects import ShadowData
    beamline, beam = traced_beamline()
    writer = make_widget("orangecontrib.shadow4.widgets.tools.ow_beamline_file_writer.OWBeamlineFileWriter")
    writer.file_name = str(tmp_path / "beamline.json")
    writer.plain_syned = plain_syned
    writer.set_input(ShadowData(beam=beam, beamline=beamline))  # automatic execution: written
    loaded = load_from_json_file(writer.file_name)
    if plain_syned:
        modules = [type(e.get_optical_element()).__module__ for e in loaded.get_beamline_elements()]
        assert all(m.startswith("syned.") for m in modules), modules
    else:
        assert loaded.to_json() == beamline.to_json()  # no beams in the file


# ------------------------------------------------------------------------------------------------
# menu Shadow4: a plain syned file is upgraded first
# ------------------------------------------------------------------------------------------------

def test_menu_loads_plain_syned(mappings):
    from syned.util.downgrade import downgrade
    from orangecontrib.shadow4.menu.ow_shadow4_menu import Shadow4Menu, needs_upgrade
    plain, _ = downgrade(a_beamline())
    plain = from_json(plain)
    assert needs_upgrade(plain)
    upgraded, notes = Shadow4Menu.convert(None, plain)  # convert() uses no menu state
    assert not needs_upgrade(upgraded)
    assert any("upgraded to shadow4" in note for note in notes)
    nodes = []
    created, report = build_canvas(upgraded, lambda n, t, p: nodes.append(make_widget(n, title=t)) or nodes[-1],
                                   lambda node: node, lambda *a: None, mappings=mappings)
    # geometrical sources are not syned: no source after downgrade (EmptyLightSource), only elements
    assert [type(w).__name__ for w in created] == ["OWMirror", "OWScreenSlits", "OWCrystal", "OWLens", "OWMirror"]
