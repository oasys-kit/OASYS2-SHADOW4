"""
Loading json files into the shadow4 widgets (menu Shadow4 > Load SHADOW4 beamline from JSON file(s)..., loader
syned_gui.json_loading in syned-gui-2): methods shared by the shadow4 source and optical element widgets.

Each widget declares the shadow4 classes it represents (syned_classes) and copies the values specific to it
(populate_specific_from_syned); both raise NotImplementedError until defined in the child widget. The values are
taken from the constructor arguments that shadow4 records with each optical element (get_constructor_arguments())
or, for sources, from the object getters. The widgets are linked through "Shadow Data".

After populating, the loader rebuilds the object with the widget and reports the differences with the file.
"""
import numpy

from syned.beamline.shape import Rectangle, Ellipse

# widget visibility callbacks: called (if the widget has them) after populating, to show the right boxes
VISIBILITY_CALLBACKS = ("set_angles_respect_to", "oe_orientation_angle_user",
                        "surface_shape_tab_visibility", "dimensions_tab_visibility", "modified_surface_tab_visibility",
                        "oe_movement_tab_visibility", "reflectivity_tab_visibility",
                        "set_aperturing", "set_open_slit_solid_stop", "set_absorption",
                        "set_TypeOfProperties", "set_visibility", "set_shift_X_flag", "set_shift_beta_X_flag")


def default_dabax():
    """The dabax files of DabaxXraylib() (the first ones in the widget lists), as written in json."""
    from dabax.dabax_xraylib import DabaxXraylib
    from shadow4.tools.s4_json import encode_argument
    return encode_argument(DabaxXraylib())["S4_DABAX"]


def dabax_file_index(dabax, key, files):
    """Index in the widget list `files` of the dabax file `key` (e.g. "file_f1f2") of a DabaxXraylib or None."""
    if dabax is None: return 0  # the default library: the first file of the lists
    name = getattr(dabax, "get_" + key)() if hasattr(dabax, "get_" + key) else None
    return files.index(name) if name in files else None


def no_file(value):
    """True for a file name meaning 'no file' (None, empty, <none>...)."""
    return value is None or (isinstance(value, str) and value.strip().lower() in ("", "none", "<none>", "<none specified>"))


def set_file_name(widget, setting, value):
    """Copy a file name into a widget setting ("" when there is none: the widget fields take no None)."""
    setattr(widget, setting, "" if no_file(value) else value)


def populate_boundary_from_syned(widget, boundary_shape):
    """Boundary of the surface widgets (is_infinite, oe_shape, dim_x/y_plus/minus). Returns notes."""
    if boundary_shape is None or type(boundary_shape).__name__ == "BoundaryShape":
        widget.is_infinite = 1
        return []
    widget.is_infinite = 0
    if isinstance(boundary_shape, Rectangle):
        x_left, x_right, y_bottom, y_top = boundary_shape.get_boundaries()
        widget.oe_shape = 0
    elif isinstance(boundary_shape, Ellipse):
        x_left, x_right, y_bottom, y_top = boundary_shape.get_boundaries()
        widget.oe_shape = 1
    else:
        widget.is_infinite = 1
        return ["boundary %s not available in this widget: infinite surface" % type(boundary_shape).__name__]
    widget.dim_x_minus, widget.dim_x_plus = -x_left, x_right
    widget.dim_y_minus, widget.dim_y_plus = -y_bottom, y_top
    return []


class _Shadow4JsonCommon:
    json_link_channel = "Shadow Data"

    @classmethod
    def syned_classes(cls):
        """The shadow4 classes this widget represents. To be defined in the child widget."""
        raise NotImplementedError("syned_classes() must be defined in " + cls.__name__)

    def populate_specific_from_syned(self, obj):
        """Copy the values specific to this widget; return a list of notes. To be defined in the child widget."""
        raise NotImplementedError("populate_specific_from_syned() must be defined in " + type(self).__name__)

    def json_equivalent(self, path, in_file, in_widget):
        """Values written differently in the file and by the widget, but meaning the same."""
        key = path.split(".")[-1]
        if key == "dabax":  # None is the default library, as the first files of the widget lists
            default = default_dabax()
            as_files = lambda value: default if value is None else value.get("S4_DABAX", value) if isinstance(value, dict) else value
            return as_files(in_file) == as_files(in_widget)
        if "file" in key and no_file(in_file) and no_file(in_widget): return True  # e.g. None and "<none>"
        if key == "angle_radial_out" and in_file is None and hasattr(self, "incidence_angle_deg"):
            return numpy.isclose(in_widget, numpy.radians(self.incidence_angle_deg))  # None: same as angle_radial
        if key == "movements":  # no movements, or inactive movements
            inactive = lambda value: value is None or (isinstance(value, dict) and not value.get("f_move", 0))
            return inactive(in_file) and inactive(in_widget)
        return False

    def _refresh_visibility(self):
        for name in VISIBILITY_CALLBACKS:
            callback = getattr(self, name, None)
            if callable(callback):
                try: callback()
                except Exception: pass


class Shadow4JsonElement(_Shadow4JsonCommon):
    """For the optical element widgets (OWOpticalElement)."""

    def populate_from_syned(self, beamline_element):
        """Copy a shadow4 beamline element (coordinates, movements, then the specific values) into the widget."""
        notes  = self._populate_coordinates_from_syned(beamline_element.get_coordinates())
        notes += self._populate_movements_from_syned(beamline_element)
        notes += list(self.populate_specific_from_syned(beamline_element.get_optical_element()) or [])
        self._refresh_visibility()
        return notes

    def _populate_coordinates_from_syned(self, coordinates):
        self.source_plane_distance = coordinates.p()
        self.image_plane_distance  = coordinates.q()
        if hasattr(self, "angles_respect_to"):
            angle_radial, angle_radial_out = coordinates.angle_radial(), coordinates.angle_radial_out()
            self.angles_respect_to     = 0  # angles to the normal, in deg
            self.incidence_angle_deg   = numpy.degrees(angle_radial)
            self.reflection_angle_deg  = numpy.degrees(angle_radial_out)
            self.incidence_angle_mrad  = 1e3 * (numpy.pi / 2 - angle_radial)
            self.reflection_angle_mrad = 1e3 * (numpy.pi / 2 - angle_radial_out)
        if hasattr(self, "oe_orientation_angle"):
            azimuthal = numpy.degrees(coordinates.angle_azimuthal()) % 360
            for index, value in enumerate((0.0, 90.0, 180.0, 270.0)):
                if numpy.isclose(azimuthal, value, atol=1e-9):
                    self.oe_orientation_angle = index
                    break
            else:
                self.oe_orientation_angle = 4
                self.oe_orientation_angle_user_value = azimuthal
        return []

    def _populate_movements_from_syned(self, beamline_element):
        movements = beamline_element.get_movements() if hasattr(beamline_element, "get_movements") else None
        if movements is None or not movements.f_move:
            if hasattr(self, "oe_movement"): self.oe_movement = 0
            return []
        if not hasattr(self, "oe_movement"): return ["movements not available in this widget: not loaded"]
        self.oe_movement          = 1
        self.oe_movement_angle_um = 2  # rad
        self.oe_movement_offset_x,   self.oe_movement_offset_y,   self.oe_movement_offset_z   = movements.get_offsets()
        self.oe_movement_rotation_x, self.oe_movement_rotation_y, self.oe_movement_rotation_z = movements.get_rotations()
        return []

    def get_beamline_element(self):
        """The beamline element as built by run_shadow4() (without input beam)."""
        element = self.get_beamline_element_instance()
        element.set_optical_element(self.get_optical_element_instance())
        element.set_coordinates(self.get_coordinates_instance())
        element.set_movements(self.get_movements_instance())
        return element


class Shadow4JsonSource(_Shadow4JsonCommon):
    """For the source widgets."""

    def populate_from_syned(self, light_source):
        """Copy a shadow4 light source (rays, seed, then the specific values) into the widget."""
        if hasattr(self, "number_of_rays"): self.number_of_rays = light_source.get_nrays()
        if hasattr(self, "seed"):           self.seed           = light_source.get_seed()
        notes = list(self.populate_specific_from_syned(light_source) or [])
        self._refresh_visibility()
        return notes


class Shadow4JsonSynchrotronSource(Shadow4JsonSource):
    """For the synchrotron source widgets (OWSynchrotronSource): electron beam, then the magnetic structure."""

    def populate_specific_from_syned(self, light_source):
        magnetic_structure = light_source.get_magnetic_structure()
        notes  = self._populate_electron_beam_from_syned(light_source.get_electron_beam(), magnetic_structure)
        notes += list(self.populate_magnetic_structure_from_syned(magnetic_structure) or [])
        return notes

    def populate_magnetic_structure_from_syned(self, magnetic_structure):
        """Copy the magnetic structure; return a list of notes. To be defined in the child widget."""
        raise NotImplementedError("populate_magnetic_structure_from_syned() must be defined in " + type(self).__name__)

    def _populate_electron_beam_from_syned(self, electron_beam, magnetic_structure):
        """
        The widget builds the electron beam from moments, sigmas or Twiss parameters, and sets flag_emittance=0
        only for "zero emittance". Chosen: zero emittance if flag_emittance=0, Twiss if there is dispersion,
        else the moments (written in the file).
        """
        try: self.populate_fields_from_electron_beam(electron_beam)  # all the representations, for display
        except Exception: pass
        self.electron_energy_in_GeV = electron_beam.energy()
        self.electron_energy_spread = electron_beam._energy_spread
        self.ring_current           = electron_beam.current()
        flag_energy_spread = getattr(magnetic_structure, "_flag_energy_spread", None)
        if flag_energy_spread is not None and hasattr(self, "flag_energy_spread"): self.flag_energy_spread = flag_energy_spread

        flag_emittance = getattr(magnetic_structure, "_flag_emittance", getattr(magnetic_structure, "_FLAG_EMITTANCE", 1))
        dispersion = electron_beam.get_dispersion_all()
        notes = []
        if not flag_emittance:
            self.type_of_properties = 3
            self.electron_beam_eta_h = self.electron_beam_etap_h = self.electron_beam_eta_v = self.electron_beam_etap_v = 0.0
            if numpy.any(numpy.array(electron_beam.get_moments_all(dispersion=False)) != 0):
                notes.append("flag_emittance=0 (emittance not used): 'Zero emittance' selected, the electron beam sizes "
                             "of the file are not kept (same rays)")
        elif numpy.any(numpy.array(dispersion) != 0):
            self.type_of_properties = 2
            (self.electron_beam_emittance_h, self.electron_beam_alpha_h, self.electron_beam_beta_h,
             self.electron_beam_emittance_v, self.electron_beam_alpha_v, self.electron_beam_beta_v) = electron_beam.get_twiss_all()
            (self.electron_beam_eta_h, self.electron_beam_etap_h,
             self.electron_beam_eta_v, self.electron_beam_etap_v) = dispersion
        else:
            self.type_of_properties = 0
            (self.moment_xx, self.moment_xxp, self.moment_xpxp,
             self.moment_yy, self.moment_yyp, self.moment_ypyp) = electron_beam.get_moments_all(dispersion=False)
        return notes
