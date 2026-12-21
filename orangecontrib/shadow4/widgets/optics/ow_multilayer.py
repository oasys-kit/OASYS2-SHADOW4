import numpy

from AnyQt.QtWidgets import QMessageBox

from orangewidget import gui
from orangewidget.settings import Setting
from orangewidget.widget import MultiInput

from oasys2.widget import gui as oasysgui
from oasys2.canvas.util.canvas_util import add_widget_parameters_to_module

from dabax.dabax_xraylib import DabaxXraylib
from dabax.dabax_files import dabax_f1f2_files

from shadow4.beamline.optical_elements.multilayers.s4_toroid_multilayer import S4ToroidMultilayer, S4ToroidMultilayerElement
from shadow4.beamline.optical_elements.multilayers.s4_conic_multilayer import S4ConicMultilayer, S4ConicMultilayerElement
from shadow4.beamline.optical_elements.multilayers.s4_plane_multilayer import S4PlaneMultilayer, S4PlaneMultilayerElement
from shadow4.beamline.optical_elements.multilayers.s4_ellipsoid_multilayer import S4EllipsoidMultilayer, S4EllipsoidMultilayerElement
from shadow4.beamline.optical_elements.multilayers.s4_hyperboloid_multilayer import S4HyperboloidMultilayer, S4HyperboloidMultilayerElement
from shadow4.beamline.optical_elements.multilayers.s4_paraboloid_multilayer import S4ParaboloidMultilayer, S4ParaboloidMultilayerElement
from shadow4.beamline.optical_elements.multilayers.s4_sphere_multilayer import S4SphereMultilayer, S4SphereMultilayerElement

from shadow4.beamline.optical_elements.multilayers.s4_numerical_mesh_multilayer import S4NumericalMeshMultilayer
from shadow4.beamline.optical_elements.multilayers.s4_additional_numerical_mesh_multilayer import S4AdditionalNumericalMeshMultilayer
from shadow4.beamline.optical_elements.multilayers.s4_additional_numerical_mesh_multilayer import S4AdditionalNumericalMeshMultilayerElement

from orangecontrib.shadow4.widgets.gui.ow_optical_element_with_surface_shape import OWOpticalElementWithSurfaceShape, SUBTAB_INNER_BOX_WIDTH
from orangecontrib.shadow4.util.shadow4_objects import MLayerPreProcessorData
from orangecontrib.shadow4.util.shadow4_util import ShadowPhysics

XRAYLIB_AVAILABLE = True

try: import xraylib
except: XRAYLIB_AVAILABLE = False

from orangecontrib.shadow4.widgets.gui.syned_json import dabax_file_index, set_file_name

class _OWMultilayer(OWOpticalElementWithSurfaceShape):
    class Inputs:
        shadow_data              = OWOpticalElementWithSurfaceShape.Inputs.shadow_data
        trigger                  = OWOpticalElementWithSurfaceShape.Inputs.trigger
        syned_data               = OWOpticalElementWithSurfaceShape.Inputs.syned_data
        oasys_surface_data       = OWOpticalElementWithSurfaceShape.Inputs.oasys_surface_data
        oasys_preprocessor_data  = OWOpticalElementWithSurfaceShape.Inputs.oasys_preprocessor_data
        mlayer_preprocessor_data = MultiInput("MLayer PreProcessor Data", MLayerPreProcessorData, default=True, auto_summary=False)

    reflectivity_source           = Setting(5) # 5=dabax
    file_refl                     = Setting("<none>")

    structure = Setting('[C,Pt]x30+Si')
    period = Setting(50.0)
    Gamma = Setting(0.4)
    density_O    = Setting(2.0)
    roughness_O  = Setting(0.0)
    density_E    = Setting(21.45)
    roughness_E  = Setting(0.0)
    density_S    = Setting(2.33)
    roughness_S  = Setting(0.0)

    DABAX_F1F2_FILE_INDEX = Setting(0)

    def __init__(self, switch_icons=True):
        super(_OWMultilayer, self).__init__(switch_icons=switch_icons)

        self.reflection_angle_deg_le.setEnabled(False)
        self.reflection_angle_rad_le.setEnabled(False)

        self.reflectivity_tab_visibility()

    def create_basic_settings_specific_subtabs(self, tabs_basic_setting): return oasysgui.createTabPage(tabs_basic_setting, "Reflectivity")

    def populate_basic_settings_specific_subtabs(self, specific_subtabs):
        subtab_reflectivity = specific_subtabs
        self.populate_tab_reflectivity(subtab_reflectivity)

    def populate_tab_reflectivity(self, subtab_reflectivity):
        box_1 = oasysgui.widgetBox(subtab_reflectivity, "Multilayer Reflectivity", addSpace=True, orientation="vertical", width=SUBTAB_INNER_BOX_WIDTH)

        reflectivity_flag_box = oasysgui.widgetBox(box_1, "", addSpace=False, orientation="vertical")
        gui.comboBox(reflectivity_flag_box, self, "reflectivity_source", label="Reflectivity source", labelWidth=150,
                     items=["pre_mlayer File",
                            "file 1D: (reflectivity vs angle)",
                            "file 1D: (reflectivity vs energy)",
                            "file 2D: (reflectivity vs energy and angle)",
                            "Internal, using xraylib " + ("**NOT AVAILABLE**" if not XRAYLIB_AVAILABLE else ""),
                            "Internal, using DABAX)",
                            ],
                     sendSelectedValue=False, orientation="horizontal",
                     tooltip="reflectivity_source", callback=self.reflectivity_tab_visibility)

        self.file_refl_box = oasysgui.widgetBox(reflectivity_flag_box, "", addSpace=False, orientation="horizontal", height=25)
        self.le_file_refl = oasysgui.lineEdit(self.file_refl_box, self, "file_refl", "File Name", labelWidth=100,
                                              valueType=str, orientation="horizontal", tooltip="file_refl")
        gui.button(self.file_refl_box, self, "...", callback=self.select_file_refl)

        self.box_xraylib_dabax = oasysgui.widgetBox(reflectivity_flag_box, "", addSpace=False, orientation="vertical") #, height=25)

        oasysgui.lineEdit(self.box_xraylib_dabax, self, "structure",
                          "ML structure [odd,even]xN+Sub: ", labelWidth=220, valueType=str,
                          orientation="horizontal", tooltip="structure", callback=self.set_structure_densities)
        oasysgui.lineEdit(self.box_xraylib_dabax, self, "period",
                          "Bilayer thick [A]: ", labelWidth=180, valueType=float,
                          orientation="horizontal", tooltip="period")
        oasysgui.lineEdit(self.box_xraylib_dabax, self, "Gamma",
                          "Gamma [even/total]: ", labelWidth=180, valueType=float,
                          orientation="horizontal", tooltip="Gamma")

        box_odd = oasysgui.widgetBox(self.box_xraylib_dabax, "", addSpace=False, orientation="horizontal")
        oasysgui.lineEdit(box_odd, self, "density_O",
                          "Odd density [g/cm3]: ", labelWidth=180, valueType=float,
                          orientation="horizontal", tooltip="density_O (auto-filled from structure; edit for compounds)")
        oasysgui.lineEdit(box_odd, self, "roughness_O",
                          "roughness [A]: ", labelWidth=90, valueType=float,
                          orientation="horizontal", tooltip="roughness_O")

        box_even = oasysgui.widgetBox(self.box_xraylib_dabax, "", addSpace=False, orientation="horizontal")
        oasysgui.lineEdit(box_even, self, "density_E",
                          "Even density [g/cm3]: ", labelWidth=180, valueType=float,
                          orientation="horizontal", tooltip="density_E (auto-filled from structure; edit for compounds)")
        oasysgui.lineEdit(box_even, self, "roughness_E",
                          "roughness [A]: ", labelWidth=90, valueType=float,
                          orientation="horizontal", tooltip="roughness_E")

        box_substrate = oasysgui.widgetBox(self.box_xraylib_dabax, "", addSpace=False, orientation="horizontal")
        oasysgui.lineEdit(box_substrate, self, "density_S",
                          "Substrate density [g/cm3]: ", labelWidth=180, valueType=float,
                          orientation="horizontal", tooltip="density_S (auto-filled from structure; edit for compounds)")
        oasysgui.lineEdit(box_substrate, self, "roughness_S",
                          "roughness [A]: ", labelWidth=90, valueType=float,
                          orientation="horizontal", tooltip="roughness_S")

        oasysgui.widgetLabel(self.box_xraylib_dabax, "(Use preprocessor for graded ML & more options)")

    def create_advanced_settings_subtabs(self, tabs_advanced_settings):
        [subtab_modified_surface, subtab_oe_movement] =  super().create_advanced_settings_subtabs(tabs_advanced_settings)
        subtab_dabax = oasysgui.createTabPage(tabs_advanced_settings, name="DABAX")
        return [subtab_modified_surface, subtab_oe_movement, subtab_dabax]

    def populate_advanced_setting_subtabs(self, advanced_setting_subtabs):
        super().populate_advanced_setting_subtabs(advanced_setting_subtabs)

        #########################################################
        # Advanced Settings / DABAX
        #########################################################
        self.dabax_box = gui.widgetBox(advanced_setting_subtabs[2], "DABAX Materials Files")
        gui.comboBox(self.dabax_box, self,
                    "DABAX_F1F2_FILE_INDEX", tooltip="DABAX_F1F2_FILE_INDEX",
                     items=dabax_f1f2_files(),
                     label="f1f2 file", addSpace=True, orientation="horizontal")

    #########################################################
    # Reflectvity Methods
    #########################################################
    def reflectivity_tab_visibility(self):
        self.file_refl_box.setVisible(False)
        self.dabax_box.setVisible(False)

        if self.reflectivity_source < 4:
            self.file_refl_box.setVisible(True)
            self.box_xraylib_dabax.setVisible(False)
        else:
            self.file_refl_box.setVisible(False)
            self.box_xraylib_dabax.setVisible(True)

        if self.reflectivity_source == 5:
            self.dabax_box.setVisible(True)

    def select_file_refl(self):
        self.le_file_refl.setText(oasysgui.selectFileFromDialog(self, self.file_refl, "Select File with Reflectivity")) #, file_extension_filter="Data Files (*.dat)"))

    def set_structure_densities(self):
        # best-effort auto-fill of density_O/E/S from the odd/even/substrate materials in "structure";
        # ShadowPhysics.getMaterialDensity() also estimates a density for compounds (mass-fraction weighted),
        # so this works as a starting point even for a compound layer, but the user should override it
        # with a proper value if higher accuracy is needed.
        try:
            structure = self.structure
            i0 = structure.find('[')
            i1 = structure.find(',')
            i2 = structure.find(']')
            i3 = structure.find('x')
            i4 = structure.find('+')
            if i0 < 0 or i1 < 0 or i2 < 0 or i3 < 0 or i4 < 0 or not (i0 < i1 < i2 < i3 < i4): return

            material_O = structure[(i0 + 1):i1].strip()
            material_E = structure[(i1 + 1):i2].strip()
            material_S = structure[(i4 + 1):].strip()

            self.density_O = round(ShadowPhysics.getMaterialDensity(material_O), 2)
            self.density_E = round(ShadowPhysics.getMaterialDensity(material_E), 2)
            self.density_S = round(ShadowPhysics.getMaterialDensity(material_S), 2)
        except:
            pass

    #########################################################
    # preprocessor
    #########################################################

    @Inputs.mlayer_preprocessor_data
    def set_mlayer_preprocessor_data(self, index, preprocessor_data):
        self.set_MLayerPreProcessorData(preprocessor_data)

    @Inputs.mlayer_preprocessor_data.insert
    def insert_mlayer_preprocessor_data(self, index, preprocessor_data):
        self.set_MLayerPreProcessorData(preprocessor_data)

    @Inputs.mlayer_preprocessor_data.remove
    def remove_mlayer_preprocessor_data(self, index):
        pass

    def set_MLayerPreProcessorData(self, data):
        if data is not None:
            if data.mlayer_data_file != MLayerPreProcessorData.NONE:
                self.file_refl = data.mlayer_data_file
                self.reflectivity_source = 0
                self.reflectivity_tab_visibility()
            else:
                QMessageBox.warning(self, "Warning", "Incompatible Preprocessor Data", QMessageBox.StandardButton.Ok)

    #########################################################
    # S4 objects
    #########################################################

    #########################################################
    # json loading (see gui/syned_json.py)
    #########################################################
    @classmethod
    def syned_classes(cls): return cls.surface_classes("Multilayer")

    def populate_specific_from_syned(self, optical_element):
        arguments, notes = self.populate_surface_shape_from_syned(optical_element)
        get = arguments.get
        self.reflectivity_source = get("f_refl", 0)
        set_file_name(self, "file_refl", get("file_refl"))
        for name in ("structure", "period", "Gamma", "roughness_O", "roughness_E", "roughness_S"):
            if name in arguments: setattr(self, name, get(name))
        for name in ("density_O", "density_E", "density_S"):  # None: calculated by shadow4 (elements only)
            density = get(name)
            if density is None: density = self._default_density(name)
            if density is None: notes.append("%s not given and not calculable (compound): widget value kept" % name)
            else: setattr(self, name, density)
        index = dabax_file_index(get("dabax"), "file_f1f2", dabax_f1f2_files())
        if index is None: notes.append("dabax f1f2 file not in the widget list: default used")
        else: self.DABAX_F1F2_FILE_INDEX = index
        return notes

    def _default_density(self, name):
        """The density shadow4 uses for a layer given without density (element of structure "[Odd,Even]xN+Substrate")."""
        import re
        match = re.match(r"\s*\[\s*([^,\]]+?)\s*,\s*([^\]]+?)\s*\]\s*x\s*\d+\s*\+\s*(\S+)", str(self.structure))
        if match is None: return None
        material = dict(density_O=match.group(1), density_E=match.group(2), density_S=match.group(3))[name]
        try:
            from dabax.dabax_xraylib import DabaxXraylib
            dabax = DabaxXraylib()
            return dabax.ElementDensity(dabax.SymbolToAtomicNumber(material))
        except Exception:
            return None

    def json_equivalent(self, path, in_file, in_widget):
        key = path.split(".")[-1]
        if key in ("density_O", "density_E", "density_S") and in_file is None:  # calculated by shadow4
            default = self._default_density(key)
            return default is not None and numpy.isclose(in_widget, default)
        return super().json_equivalent(path, in_file, in_widget)

    def get_optical_element_instance(self):

        # possible change of limits to match with the surface data file (must be done before creating multilayer)
        if self.modified_surface: self.congruence_surface_data_file()

        #  Convexity: NONE = -1  UPWARD = 0  DOWNWARD = 1
        #  Direction:  TANGENTIAL = 0  SAGITTAL = 1
        #  Side:  SOURCE = 0  IMAGE = 1

        try:    name = self.getNode().title
        except: name = "Multilayer"

        if self.reflectivity_source == 5:
            dabax = DabaxXraylib(file_f1f2="%s" % dabax_f1f2_files()[self.DABAX_F1F2_FILE_INDEX])
        else:
            dabax = None

        if self.surface_shape_type == 0:
            multilayer = S4PlaneMultilayer(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                f_refl=self.reflectivity_source,
                file_refl=self.file_refl,  # preprocessor file fir f_refl=0,2,3,4
                structure=self.structure,
                period=self.period,
                Gamma=self.Gamma,
                density_O=self.density_O,
                roughness_O=self.roughness_O,
                density_E=self.density_E,
                roughness_E=self.roughness_E,
                density_S=self.density_S,
                roughness_S=self.roughness_S,
                dabax=dabax,
            )
        elif self.surface_shape_type == 1:
            print("FOCUSING DISTANCES: convexity:  ", numpy.logical_not(self.surface_curvature).astype(int))
            print("FOCUSING DISTANCES: internal/external:  ", self.surface_shape_parameters)
            print("FOCUSING DISTANCES: radius:  ", self.spherical_radius)
            print("FOCUSING DISTANCES: p:  ", self.get_focusing_p())
            print("FOCUSING DISTANCES: q:  ", self.get_focusing_q())
            print("FOCUSING DISTANCES: grazing angle:  ", self.get_focusing_grazing_angle())

            multilayer = S4SphereMultilayer(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                surface_calculation=self.surface_shape_parameters, # INTERNAL = 0  EXTERNAL = 1
                is_cylinder=self.is_cylinder,
                cylinder_direction=self.cylinder_orientation, #  Direction:  TANGENTIAL = 0  SAGITTAL = 1
                convexity=numpy.logical_not(self.surface_curvature).astype(int), #  Convexity: NONE = -1  UPWARD = 0  DOWNWARD = 1
                radius=self.spherical_radius,
                p_focus=self.get_focusing_p(),
                q_focus=self.get_focusing_q(),
                grazing_angle=self.get_focusing_grazing_angle(),
                # inputs related to multilayer reflectivity
                f_refl=self.reflectivity_source,
                file_refl=self.file_refl,  # preprocessor file fir f_refl=0,2,3,4
                structure=self.structure,
                period=self.period,
                Gamma=self.Gamma,
                density_O=self.density_O,
                roughness_O=self.roughness_O,
                density_E=self.density_E,
                roughness_E=self.roughness_E,
                density_S=self.density_S,
                roughness_S=self.roughness_S,
                dabax=dabax,
            )
        elif self.surface_shape_type == 2:
            multilayer = S4EllipsoidMultilayer(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                surface_calculation=self.surface_shape_parameters, # INTERNAL = 0  EXTERNAL = 1
                is_cylinder=self.is_cylinder,
                cylinder_direction=self.cylinder_orientation, #  Direction:  TANGENTIAL = 0  SAGITTAL = 1
                convexity=numpy.logical_not(self.surface_curvature).astype(int), #  Convexity: NONE = -1  UPWARD = 0  DOWNWARD = 1
                min_axis=self.ellipse_hyperbola_semi_minor_axis * 2, # todo: check factor 2
                maj_axis=self.ellipse_hyperbola_semi_major_axis * 2, # todo: check factor 2
                pole_to_focus=self.angle_of_majax_and_pole, # todo: change variable name
                p_focus=self.get_focusing_p(),
                q_focus=self.get_focusing_q(),
                grazing_angle=self.get_focusing_grazing_angle(),
                # inputs related to multilayer reflectivity
                f_refl=self.reflectivity_source,
                file_refl=self.file_refl,  # preprocessor file fir f_refl=0,2,3,4
                structure=self.structure,
                period=self.period,
                Gamma=self.Gamma,
                density_O=self.density_O,
                roughness_O=self.roughness_O,
                density_E=self.density_E,
                roughness_E=self.roughness_E,
                density_S=self.density_S,
                roughness_S=self.roughness_S,
                dabax=dabax,
            )
        elif self.surface_shape_type == 3:
            multilayer = S4HyperboloidMultilayer(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                surface_calculation=self.surface_shape_parameters, # INTERNAL = 0  EXTERNAL = 1
                is_cylinder=self.is_cylinder,
                cylinder_direction=self.cylinder_orientation, #  Direction:  TANGENTIAL = 0  SAGITTAL = 1
                convexity=numpy.logical_not(self.surface_curvature).astype(int), #  Convexity: NONE = -1  UPWARD = 0  DOWNWARD = 1
                min_axis=0.0,
                maj_axis=0.0,
                pole_to_focus=self.angle_of_majax_and_pole, # todo: change variable name
                p_focus=self.get_focusing_p(),
                q_focus=self.get_focusing_q(),
                grazing_angle=self.get_focusing_grazing_angle(),
                # inputs related to multilayer reflectivity
                f_refl=self.reflectivity_source,
                file_refl=self.file_refl,  # preprocessor file fir f_refl=0,2,3,4
                structure=self.structure,
                period=self.period,
                Gamma=self.Gamma,
                density_O=self.density_O,
                roughness_O=self.roughness_O,
                density_E=self.density_E,
                roughness_E=self.roughness_E,
                density_S=self.density_S,
                roughness_S=self.roughness_S,
                dabax=dabax,
            )
        elif self.surface_shape_type == 4:
            multilayer = S4ParaboloidMultilayer(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                surface_calculation=self.surface_shape_parameters, # INTERNAL = 0  EXTERNAL = 1
                is_cylinder=self.is_cylinder,
                cylinder_direction=self.cylinder_orientation, #  Direction:  TANGENTIAL = 0  SAGITTAL = 1
                convexity=numpy.logical_not(self.surface_curvature).astype(int), #  Convexity: NONE = -1  UPWARD = 0  DOWNWARD = 1
                parabola_parameter=self.paraboloid_parameter,
                at_infinity=self.focus_location, #  Side:  Side.SOURCE: SOURCE = 0  IMAGE = 1
                pole_to_focus=self.angle_of_majax_and_pole, # todo: rename this input
                p_focus=self.get_focusing_p(),
                q_focus=self.get_focusing_q(),
                grazing_angle=self.get_focusing_grazing_angle(),
                # inputs related to multilayer reflectivity
                f_refl=self.reflectivity_source,
                file_refl=self.file_refl,  # preprocessor file fir f_refl=0,2,3,4
                structure=self.structure,
                period=self.period,
                Gamma=self.Gamma,
                density_O=self.density_O,
                roughness_O=self.roughness_O,
                density_E=self.density_E,
                roughness_E=self.roughness_E,
                density_S=self.density_S,
                roughness_S=self.roughness_S,
                dabax=dabax,
            )
        elif self.surface_shape_type == 5:
            multilayer = S4ToroidMultilayer(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                surface_calculation=self.surface_shape_parameters, # INTERNAL = 0  EXTERNAL = 1
                min_radius=self.torus_minor_radius,
                maj_radius=self.torus_major_radius, # tangential radius
                f_torus=self.toroidal_mirror_pole_location,
                p_focus=self.get_focusing_p(),
                q_focus=self.get_focusing_q(),
                grazing_angle=self.get_focusing_grazing_angle(),
                # inputs related to multilayer reflectivity
                f_refl=self.reflectivity_source,
                file_refl=self.file_refl,  # preprocessor file fir f_refl=0,2,3,4
                structure=self.structure,
                period=self.period,
                Gamma=self.Gamma,
                density_O=self.density_O,
                roughness_O=self.roughness_O,
                density_E=self.density_E,
                roughness_E=self.roughness_E,
                density_S=self.density_S,
                roughness_S=self.roughness_S,
                dabax=dabax,
            )
        elif self.surface_shape_type == 6:
            multilayer = S4ConicMultilayer(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                conic_coefficients=[
                     self.conic_coefficient_0,self.conic_coefficient_1,self.conic_coefficient_2,
                     self.conic_coefficient_3,self.conic_coefficient_4,self.conic_coefficient_5,
                     self.conic_coefficient_6,self.conic_coefficient_7,self.conic_coefficient_8,
                     self.conic_coefficient_9],
                # inputs related to multilayer reflectivity
                f_refl=self.reflectivity_source,
                file_refl=self.file_refl,  # preprocessor file fir f_refl=0,2,3,4
                structure=self.structure,
                period=self.period,
                Gamma=self.Gamma,
                density_O=self.density_O,
                roughness_O=self.roughness_O,
                density_E=self.density_E,
                roughness_E=self.roughness_E,
                density_S=self.density_S,
                roughness_S=self.roughness_S,
                dabax=dabax,
            )

        # if error is selected...

        if self.modified_surface:
            return S4AdditionalNumericalMeshMultilayer(name=name,
                                                   ideal_multilayer=multilayer,
                                                   numerical_mesh_multilayer=S4NumericalMeshMultilayer(
                                                       surface_data_file=self.ms_defect_file_name,
                                                       boundary_shape=None),
                                                   )
        else:
            return multilayer

    def get_beamline_element_instance(self):
        if self.modified_surface:
            return S4AdditionalNumericalMeshMultilayerElement()
        else:
            if self.surface_shape_type == 0:   return S4PlaneMultilayerElement()
            elif self.surface_shape_type == 1: return S4SphereMultilayerElement()
            elif self.surface_shape_type == 2: return S4EllipsoidMultilayerElement()
            elif self.surface_shape_type == 3: return S4HyperboloidMultilayerElement()
            elif self.surface_shape_type == 4: return S4ParaboloidMultilayerElement()
            elif self.surface_shape_type == 5: return S4ToroidMultilayerElement()
            elif self.surface_shape_type == 6: return S4ConicMultilayerElement()


    def calculate_incidence_angle_mrad(self):
        super().calculate_incidence_angle_mrad()

        self.reflection_angle_deg = self.incidence_angle_deg
        self.reflection_angle_mrad = self.incidence_angle_mrad

    def calculate_incidence_angle_deg(self):
        super().calculate_incidence_angle_deg()

        self.reflection_angle_deg = self.incidence_angle_deg
        self.reflection_angle_mrad = self.incidence_angle_mrad

class OWMultilayer(_OWMultilayer):
    name        = "Generic Multilayer"
    description = "Shadow Multilayer"
    icon        = "icons/plane_multilayer.png"

    priority = 1.391

    def get_oe_type(self):
        return "multilayer", "Multilayer"

add_widget_parameters_to_module(__name__)

if __name__ == "__main__":
    import sys
    from shadow4.beamline.s4_beamline import S4Beamline
    from orangecontrib.shadow4.util.shadow4_objects import ShadowData
    def get_test_beam():
        from shadow4.beamline.s4_beamline import S4Beamline

        beamline = S4Beamline()

        #
        #
        #
        from shadow4.sources.source_geometrical.source_geometrical import SourceGeometrical
        light_source = SourceGeometrical(name='SourceGeometrical', nrays=5000, seed=5676561)
        light_source.set_spatial_type_point()
        light_source.set_depth_distribution_off()
        light_source.set_angular_distribution_uniform(hdiv1=-0.000000, hdiv2=0.000000, vdiv1=-0.000000, vdiv2=0.000000)
        light_source.set_energy_distribution_uniform(value_min=12000.000000, value_max=13000.000000, unit='eV')
        light_source.set_polarization(polarization_degree=1.000000, phase_diff=0.000000, coherent_beam=0)
        beam = light_source.get_beam()

        beamline.set_light_source(light_source)

        return ShadowData(beam=beam, beamline=S4Beamline(light_source=light_source))

    from AnyQt.QtWidgets import QApplication
    a = QApplication(sys.argv)
    ow = OWMultilayer()
    ow.file_refl = '/home/srio/Oasys/mlayer.dat'
    ow.set_shadow_data(get_test_beam())
    # ow.modified_surface = 1
    # ow.ms_defect_file_name = "/users/srio/Oasys/lens_profile_2D.h5"
    # ow.modified_surface_tab_visibility()
    ow.show()
    a.exec()
    ow.saveSettings()