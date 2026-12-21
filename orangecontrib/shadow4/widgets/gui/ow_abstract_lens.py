import numpy, copy

from AnyQt.QtWidgets import QMessageBox

from orangewidget import gui
from orangewidget.settings import Setting
from oasys2.widget import gui as oasysgui
from orangewidget.widget import Input

from syned.beamline.element_coordinates import ElementCoordinates
from syned.beamline.shape import Circle, Rectangle, Ellipse

from dabax.dabax_files import dabax_f1f2_files, dabax_crosssec_files

from orangecontrib.shadow4.widgets.gui.ow_optical_element import OWOpticalElement
from orangecontrib.shadow4.util.shadow4_objects import PreReflPreProcessorData

from orangecontrib.shadow4.util.shadow4_util import ShadowPhysics

XRAYLIB_AVAILABLE = True

try: import xraylib
except: XRAYLIB_AVAILABLE = False

from orangecontrib.shadow4.widgets.gui.syned_json import dabax_file_index, set_file_name

class OWAbstractLens(OWOpticalElement):
    surface_shape           = Setting(2)
    convex_to_the_beam      = Setting(0)
    has_finite_diameter     = Setting(0)
    diameter                = Setting(632.0)
    diameter_h              = Setting(632.0)
    is_cylinder             = Setting(0)
    cylinder_angle          = Setting(0)
    ri_calculation_mode     = Setting(0)
    prerefl_file            = Setting("<none>")
    refraction_index        = Setting(1.0)
    attenuation_coefficient = Setting(0.0)
    radius                  = Setting(100.0)
    interthickness          = Setting(30.0)
    material                = Setting("Be")
    density                 = Setting(1.484)
    f_fresnel               = Setting(0) # 0=no Fresnel transmission amplitudes (t_s=t_p=1), 1=Fresnel transmission amplitudes

    DABAX_F1F2_FILE_INDEX = Setting(0)
    DABAX_CROSSSEC_FILE_INDEX = Setting(0)

    class Inputs:
        shadow_data                = OWOpticalElement.Inputs.shadow_data
        trigger                    = OWOpticalElement.Inputs.trigger
        syned_data                 = OWOpticalElement.Inputs.syned_data
        prerefl_preprocessor_data  = Input("PreRefl PreProcessor Data", PreReflPreProcessorData, default=True, auto_summary=False)

    def __init__(self):
        super().__init__(has_footprint=False, show_tab_advanced_settings=True, show_tab_help=True)
        self.set_ri_calculation_mode()

    def populate_tab_position(self, tab_position):
        self.orientation_box = oasysgui.widgetBox(tab_position, "Optical Element Orientation", addSpace=True,
                                                  orientation="vertical")

        oasysgui.lineEdit(self.orientation_box, self, "source_plane_distance",
                          "Source Plane Distance to First Interface (P)", labelWidth=260,
                          valueType=float, orientation="horizontal", tooltip="source_plane_distance")
        oasysgui.lineEdit(self.orientation_box, self, "image_plane_distance",
                          "Last Interface Distance to Image plane (Q)", labelWidth=260,
                          valueType=float, orientation="horizontal", tooltip="image_plane_distance")

    def create_basic_settings_subtabs(self, tabs_basic_settings):
        return oasysgui.createTabPage(tabs_basic_settings, "Lens")  # to be populated

    def populate_basic_setting_subtabs(self, basic_setting_subtabs):
        lens_box = oasysgui.widgetBox(basic_setting_subtabs, "Lens Parameters", addSpace=False, orientation="vertical",
                                      height=400)

        self.populate_lens_aperture(lens_box)

        gui.comboBox(lens_box, self, "surface_shape", label="Surface Shape", tooltip="surface_shape", labelWidth=260,
                     items=["Plane", "Sphere", "Paraboloid"], callback=self.set_surface_shape, sendSelectedValue=False,
                     orientation="horizontal")

        self.surface_shape_box = oasysgui.widgetBox(lens_box, "", addSpace=False, orientation="vertical")
        self.surface_shape_box_empty = oasysgui.widgetBox(lens_box, "", addSpace=False, orientation="vertical", height=24)

        oasysgui.lineEdit(self.surface_shape_box, self, "radius", "Curvature Radius 'R' [\u03bcm]", tooltip="radius",
                          labelWidth=260, valueType=float, orientation="horizontal")

        self.set_surface_shape()

        oasysgui.lineEdit(lens_box, self, "interthickness", "Apex Thickness 'at' [\u03bcm]", tooltip="interthickness",
                          labelWidth=260, valueType=float, orientation="horizontal")

        gui.comboBox(lens_box, self, "convex_to_the_beam", label="1st interface exposed to the beam",
                     tooltip="convex_to_the_beam", labelWidth=310,
                     items=["Concave", "Convex"], sendSelectedValue=False, orientation="horizontal")

        gui.comboBox(lens_box, self, "is_cylinder", label="Cylindrical", tooltip="is_cylinder", labelWidth=310,
                     items=["No", "Yes"], callback=self.set_cylindrical, sendSelectedValue=False, orientation="horizontal")

        self.box_cyl = oasysgui.widgetBox(lens_box, "", addSpace=False, orientation="vertical")
        self.box_cyl_empty = oasysgui.widgetBox(lens_box, "", addSpace=False, orientation="vertical", height=24)

        gui.comboBox(self.box_cyl, self, "cylinder_angle", label="Cylinder Angle (deg)", tooltip="cylinder_angle", labelWidth=260,
                     items=["0 (Meridional)", "90 (Sagittal)"], sendSelectedValue=False, orientation="horizontal")

        self.set_cylindrical()

        gui.comboBox(lens_box, self, "ri_calculation_mode", label="Refraction Index calculation mode", labelWidth=260,
                     tooltip="ri_calculation_mode",
                     items=["User Parameters",
                            "PreRefl File",
                            "Internal, using xraylib " + ("**NOT AVAILABLE**" if not XRAYLIB_AVAILABLE else ""),
                            "Internal, using DABAX",
                            ],
                     callback=self.set_ri_calculation_mode,
                     sendSelectedValue=False, orientation="horizontal")

        self.calculation_mode_1 = oasysgui.widgetBox(lens_box, "", addSpace=False, orientation="vertical")
        oasysgui.lineEdit(self.calculation_mode_1, self, "refraction_index", "Refraction index",
                          tooltip="refraction_index", labelWidth=260, valueType=float, orientation="horizontal")
        oasysgui.lineEdit(self.calculation_mode_1, self, "attenuation_coefficient", "Attenuation coefficient [m-1]",
                          tooltip="attenuation_coefficient", labelWidth=260, valueType=float, orientation="horizontal")

        self.calculation_mode_2 = oasysgui.widgetBox(lens_box, "", addSpace=False, orientation="vertical")
        file_box = oasysgui.widgetBox(self.calculation_mode_2, "", addSpace=True, orientation="horizontal")
        self.le_file_prerefl = oasysgui.lineEdit(file_box, self, "prerefl_file", "File Prerefl", tooltip="prerefl_file",
                                                 labelWidth=100, valueType=str, orientation="horizontal")
        gui.button(file_box, self, "...", callback=self.select_file_prerefl)

        self.calculation_mode_3 = oasysgui.widgetBox(lens_box, "", addSpace=False, orientation="vertical")
        mat_box = oasysgui.widgetBox(self.calculation_mode_3, "", addSpace=True, orientation="horizontal")
        oasysgui.lineEdit(mat_box, self, "material", "Lens material", tooltip="material",
                          labelWidth=90, valueType=str, orientation="horizontal", callback=self.set_Density)
        oasysgui.lineEdit(mat_box, self, "density", "density [g/cm3]", tooltip="density",
                                                 labelWidth=110, valueType=float, orientation="horizontal")

        gui.comboBox(lens_box, self, "f_fresnel", label="Transmission amplitudes", tooltip="f_fresnel", labelWidth=260,
                     items=["Not applied (t_s=t_p=1)", "Fresnel"],
                     sendSelectedValue=False, orientation="horizontal")

    def populate_lens_aperture(self, lens_box):
        gui.comboBox(lens_box, self, "has_finite_diameter", label="Lens aperture", tooltip="has_finite_diameter",
                     labelWidth=260, items=["Infinite", "Circle", "Square", "Ellipse", "Rectangle"],
                     callback=self.set_diameter, sendSelectedValue=False, orientation="horizontal")

        self.diameter_box = oasysgui.widgetBox(lens_box, "", addSpace=False, orientation="vertical")
        self.diameter_box_empty = oasysgui.widgetBox(lens_box, "", addSpace=False, orientation="vertical", height=24)

        oasysgui.lineEdit(self.diameter_box, self, "diameter", "Physical Aperture 'A' [μm]", tooltip= "diameter",
                          labelWidth=260, valueType=float, orientation="horizontal")

        self.diameter_h_box = oasysgui.widgetBox(lens_box, "", addSpace=False, orientation="vertical")

        oasysgui.lineEdit(self.diameter_h_box, self, "diameter_h", "Physical Aperture Horizontal [μm]", tooltip="diameter_h",
                          labelWidth=260, valueType=float, orientation="horizontal")

        self.set_diameter()

    #########################################################
    # json loading (see gui/syned_json.py)
    #########################################################
    def populate_lens_from_syned(self, arguments):
        """The values shared by the lens and the CRL (S4Lens, S4CRL constructor arguments). Returns notes."""
        notes = []
        get = arguments.get
        um = 1e-6
        notes += self._populate_lens_boundary_from_syned(get("boundary_shape"))
        self.material, self.density = get("material", ""), get("density", 1.0)
        self.interthickness = get("thickness", 0.0) / um
        self.surface_shape  = get("surface_shape", 1)
        if self.surface_shape == 3: notes.append("conic surface shape not available in this widget")
        self.convex_to_the_beam = get("convex_to_the_beam", 1)
        cylinder_angle = get("cylinder_angle", 0)
        self.is_cylinder = 1 if cylinder_angle else 0
        if cylinder_angle: self.cylinder_angle = cylinder_angle - 1
        self.ri_calculation_mode     = get("ri_calculation_mode", 0)
        set_file_name(self, "prerefl_file", get("prerefl_file"))
        self.refraction_index        = get("refraction_index", 1.0)
        self.attenuation_coefficient = get("attenuation_coefficient", 0.0)
        self.radius                  = get("radius", 0.0) / um
        if "f_fresnel" in arguments: self.f_fresnel = get("f_fresnel")
        for key, files, setting in (("file_f1f2", dabax_f1f2_files(), "DABAX_F1F2_FILE_INDEX"),
                                    ("file_CrossSec", dabax_crosssec_files(), "DABAX_CROSSSEC_FILE_INDEX")):
            index = dabax_file_index(get("dabax"), key, files)
            if index is None: notes.append("dabax %s not in the widget list: default used" % key)
            else: setattr(self, setting, index)
        return notes

    def _populate_lens_boundary_from_syned(self, boundary_shape):
        um = 1e-6
        if boundary_shape is None or type(boundary_shape).__name__ == "BoundaryShape":
            self.has_finite_diameter = 0
            return []
        centered = lambda a, b: numpy.isclose(a, -b)
        if isinstance(boundary_shape, Circle) and numpy.allclose(boundary_shape.get_center(), 0.0):
            self.has_finite_diameter, self.diameter = 1, 2 * boundary_shape.get_radius() / um
            return []
        if isinstance(boundary_shape, (Rectangle, Ellipse)):
            x_min, x_max, y_min, y_max = boundary_shape.get_boundaries()
            if centered(x_min, x_max) and centered(y_min, y_max):
                self.diameter_h, self.diameter = (x_max - x_min) / um, (y_max - y_min) / um
                if isinstance(boundary_shape, Ellipse):       self.has_finite_diameter = 3
                elif numpy.isclose(x_max, y_max):             self.has_finite_diameter = 2
                else:                                         self.has_finite_diameter = 4
                return []
        self.has_finite_diameter = 0
        return ["aperture %s (not centered or not available in this widget): infinite lens" % type(boundary_shape).__name__]

    def get_lens_boundary_shape(self):
        um_to_si = 1e-6

        if self.has_finite_diameter == 0:
            return None
        elif self.has_finite_diameter == 1:
            return Circle(radius=um_to_si * self.diameter * 0.5)
        elif self.has_finite_diameter == 2:
            half_aperture = um_to_si * self.diameter * 0.5
            return Rectangle(x_left=-half_aperture, x_right=half_aperture,
                             y_bottom=-half_aperture, y_top=half_aperture)
        elif self.has_finite_diameter == 3:
            half_x = um_to_si * self.diameter_h * 0.5
            half_y = um_to_si * self.diameter * 0.5
            return Ellipse(a_axis_min=-half_x, a_axis_max=half_x, b_axis_min=-half_y, b_axis_max=half_y)
        else: # 4: Rectangle
            half_x = um_to_si * self.diameter_h * 0.5
            half_y = um_to_si * self.diameter * 0.5
            return Rectangle(x_left=-half_x, x_right=half_x, y_bottom=-half_y, y_top=half_y)

    def create_advanced_settings_subtabs(self, tabs_advanced_settings):
        subtab_dabax = oasysgui.createTabPage(tabs_advanced_settings, name="DABAX")
        return [subtab_dabax]

    def populate_advanced_setting_subtabs(self, advanced_setting_subtabs):
        super().populate_advanced_setting_subtabs(advanced_setting_subtabs)

        #########################################################
        # Advanced Settings / DABAX
        #########################################################
        self.dabax_box = gui.widgetBox(advanced_setting_subtabs[0], "DABAX Materials Files")
        gui.comboBox(self.dabax_box, self,
                    "DABAX_F1F2_FILE_INDEX", tooltip="DABAX_F1F2_FILE_INDEX",
                     items=dabax_f1f2_files(),
                     label="f1f2 file", addSpace=True, orientation="horizontal")
        gui.comboBox(self.dabax_box, self,
                    "DABAX_CROSSSEC_FILE_INDEX", tooltip="DABAX_CROSSSEC_FILE_INDEX",
                     items=dabax_crosssec_files(),
                     label="CrossSec file", addSpace=True, orientation="horizontal")

    def set_surface_shape(self):
        self.surface_shape_box.setVisible(self.surface_shape > 0)
        self.surface_shape_box_empty.setVisible(self.surface_shape == 0)

    def set_diameter(self):
        self.diameter_box.setVisible(self.has_finite_diameter > 0)
        self.diameter_box_empty.setVisible(self.has_finite_diameter == 0)
        self.diameter_h_box.setVisible(self.has_finite_diameter in (3, 4))

    def set_cylindrical(self):
        self.box_cyl.setVisible(self.is_cylinder == 1)
        self.box_cyl_empty.setVisible(self.is_cylinder == 0)

    def set_ri_calculation_mode(self):
        self.calculation_mode_1.setVisible(self.ri_calculation_mode == 0)
        self.calculation_mode_2.setVisible(self.ri_calculation_mode == 1)
        self.calculation_mode_3.setVisible(self.ri_calculation_mode > 1)
        self.dabax_box.setVisible(self.ri_calculation_mode == 3)

    def select_file_prerefl(self):
        self.le_file_prerefl.setText(oasysgui.selectFileFromDialog(self, self.prerefl_file, "Select File Prerefl",
                                                                   file_extension_filter="Data Files (*.dat)"))

    @Inputs.prerefl_preprocessor_data
    def set_PreReflPreProcessorData(self, data):
        if data is not None:
            if data.prerefl_data_file != PreReflPreProcessorData.NONE:
                self.prerefl_file = data.prerefl_data_file
                self.le_file_prerefl.setText(self.prerefl_file)
                self.ri_calculation_mode = 1
                self.set_ri_calculation_mode()
            else:
                QMessageBox.warning(self, "Warning", "Incompatible Preprocessor Data", QMessageBox.StandardButton.Ok)

    def set_Density(self):
        if not self.material is None:
            if not self.material.strip() == "":
                self.material = self.material.strip()
                self.density = ShadowPhysics.getMaterialDensity(self.material)

    # ----------------------------------------------------
    # from OpticalElement

    def get_coordinates_instance(self):
        return ElementCoordinates(
                p=self.source_plane_distance,
                q=self.image_plane_distance,
                angle_radial=0.0,
                angle_azimuthal=0.0,
                angle_radial_out=numpy.pi,
                )
