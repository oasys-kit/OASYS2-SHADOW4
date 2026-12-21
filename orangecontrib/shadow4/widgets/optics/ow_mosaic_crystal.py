import numpy

from AnyQt.QtWidgets import QMessageBox

from orangewidget import gui
from orangewidget.settings import Setting
from orangewidget.widget import Input
from oasys2.widget import gui as oasysgui
from oasys2.canvas.util.canvas_util import add_widget_parameters_to_module

from dabax.dabax_xraylib import DabaxXraylib
from dabax.dabax_files import dabax_f0_files, dabax_f1f2_files, dabax_crosssec_files

from shadow4.beamline.optical_elements.mosaic_crystals.s4_plane_mosaic_crystal import                                       S4PlaneMosaicCrystal,                   S4PlaneMosaicCrystalElement
from shadow4.beamline.optical_elements.mosaic_crystals.s4_sphere_mosaic_crystal import                                     S4SphereMosaicCrystal,                  S4SphereMosaicCrystalElement
from shadow4.beamline.optical_elements.mosaic_crystals.s4_paraboloid_mosaic_crystal import                             S4ParaboloidMosaicCrystal,              S4ParaboloidMosaicCrystalElement
from shadow4.beamline.optical_elements.mosaic_crystals.s4_ellipsoid_mosaic_crystal import                               S4EllipsoidMosaicCrystal,               S4EllipsoidMosaicCrystalElement
from shadow4.beamline.optical_elements.mosaic_crystals.s4_hyperboloid_mosaic_crystal import                           S4HyperboloidMosaicCrystal,             S4HyperboloidMosaicCrystalElement
from shadow4.beamline.optical_elements.mosaic_crystals.s4_conic_mosaic_crystal import                                       S4ConicMosaicCrystal,                   S4ConicMosaicCrystalElement
from shadow4.beamline.optical_elements.mosaic_crystals.s4_toroid_mosaic_crystal import                                     S4ToroidMosaicCrystal,                  S4ToroidMosaicCrystalElement
from shadow4.beamline.optical_elements.mosaic_crystals.s4_numerical_mesh_mosaic_crystal import                      S4NumericalMeshMosaicCrystal,           S4NumericalMeshMosaicCrystalElement
from shadow4.beamline.optical_elements.mosaic_crystals.s4_additional_numerical_mesh_mosaic_crystal import S4AdditionalNumericalMeshMosaicCrystal, S4AdditionalNumericalMeshMosaicCrystalElement

from orangecontrib.shadow4.widgets.gui.ow_optical_element_with_surface_shape import OWOpticalElementWithSurfaceShape
from orangecontrib.shadow4.util.shadow4_objects import BraggPreProcessorData

XRAYLIB_AVAILABLE = True

try: import xraylib
except: XRAYLIB_AVAILABLE = False

from orangecontrib.shadow4.widgets.gui.syned_json import dabax_file_index, set_file_name

class _OWMosaicCrystal(OWOpticalElementWithSurfaceShape):
    class Inputs:
        shadow_data             = OWOpticalElementWithSurfaceShape.Inputs.shadow_data
        trigger                 = OWOpticalElementWithSurfaceShape.Inputs.trigger
        syned_data              = OWOpticalElementWithSurfaceShape.Inputs.syned_data
        oasys_surface_data      = OWOpticalElementWithSurfaceShape.Inputs.oasys_surface_data
        oasys_preprocessor_data = OWOpticalElementWithSurfaceShape.Inputs.oasys_preprocessor_data
        bragg_preprocessor_data = Input("VLS-PGM PreProcessor Data", BraggPreProcessorData, default=True, auto_summary=False)


    #########################################################
    # crystal
    #########################################################

    diffraction_calculation = Setting(1)

    file_diffraction_profile = Setting("diffraction_profile.dat")
    user_defined_bragg_angle = Setting(14.223)
    user_defined_asymmetry_angle = Setting(0.0)

    CRYSTALS = DabaxXraylib().Crystal_GetCrystalsList()
    user_defined_crystal = Setting(0)

    user_defined_h = Setting(1)
    user_defined_k = Setting(1)
    user_defined_l = Setting(1)

    file_crystal_parameters = Setting("bragg.dat")
    crystal_auto_setting = Setting(1)
    units_in_use = Setting(0)
    photon_energy = Setting(8000.0)
    photon_wavelength = Setting(1.0)

    # is_thick = Setting(1)
    thickness = Setting(1e-3)
    mosaicity_fwhm_deg = Setting(0.4)
    mosaicity_profile_flag = Setting(0)  # 0=Gaussian, 1=External

    calculation_method = Setting(0)             # 0=macroscopic (1992 model), 1=Monte Carlo
    mc_crystallite_thickness_flag = Setting(0)  # 0=automatic (factor x amplitude extinction depth), 1=user-defined
    mc_crystallite_factor = Setting(0.3)        # crystallite thickness / primary extinction depth (amplitude)
    mc_crystallite_thickness = Setting(1e-6)    # crystallite thickness [m]
    mc_max_energies = Setting(21)               # max number of energies for the crystallite curves

    planes_angle = Setting(0.0)
    # below_onto_bragg_planes = Setting(-1)
    # method_efields_management = Setting(0)



    DABAX_F0_FILE_INDEX = Setting(0)
    DABAX_F1F2_FILE_INDEX = Setting(0)

    def __init__(self):
        super(_OWMosaicCrystal, self).__init__()
        # with crystals no "internal surface parameters" allowed. Fix value and hide selecting combo:
        self.surface_shape_parameters = 1
        self.surface_shape_internal_external_box.setVisible(False)
        self.crystal_diffraction_tab_visibility()

    def create_basic_settings_specific_subtabs(self, tabs_basic_setting):
        subtab_crystal_diffraction = oasysgui.createTabPage(tabs_basic_setting, "Diffraction")    # to be populated
        subtab_crystal_geometry = oasysgui.createTabPage(tabs_basic_setting, "Geometry")    # to be populated

        return subtab_crystal_diffraction, subtab_crystal_geometry

    def populate_basic_settings_specific_subtabs(self, specific_subtabs):
        subtab_crystal_diffraction, subtab_crystal_geometry = specific_subtabs

        #########################################################
        # Basic Settings / Crystal Diffraction
        #########################################################
        self.populate_tab_crystal_diffraction(subtab_crystal_diffraction)

        #########################################################
        # Basic Settings / Crystal Geometry
        #########################################################
        self.populate_tab_crystal_geometry(subtab_crystal_geometry)

    def populate_tab_crystal_diffraction(self, subtab_crystal_diffraction):
        crystal_box = oasysgui.widgetBox(subtab_crystal_diffraction, "Diffraction Settings", addSpace=True, orientation="vertical")

        gui.comboBox(crystal_box, self, "diffraction_calculation", tooltip="diffraction_calculation",
                     label="Diffraction Profile", labelWidth=120,
                     items=["Calculated internally with xraylib "  + ("**NOT AVAILABLE**" if not XRAYLIB_AVAILABLE else ""),
                            "Calculated internally with DABAX",
                            "Bragg preprocessor file v1",
                            "Bragg preprocessor file v2",
                            # "User File (energy-independent) *NYI*",  # TODO IMPLEMENT
                            # "User File (energy-dependent) *NYI*",  # TODO IMPLEMENT
                            ],
                     sendSelectedValue=False, orientation="horizontal",
                     callback=self.crystal_diffraction_tab_visibility)

        gui.separator(crystal_box)


        ## preprocessor file
        self.crystal_box_1 = oasysgui.widgetBox(crystal_box, "", addSpace=False, orientation="vertical")

        file_box = oasysgui.widgetBox(self.crystal_box_1, "", addSpace=False, orientation="horizontal", height=30)

        self.le_file_crystal_parameters = oasysgui.lineEdit(file_box, self, "file_crystal_parameters",
                                                            "File (preprocessor)", tooltip="file_crystal_parameters",
                                                            labelWidth=150, valueType=str, orientation="horizontal")

        gui.button(file_box, self, "...", callback=self.select_file_crystal_parameters)

        ## xoppy file
        self.crystal_box_2 = oasysgui.widgetBox(crystal_box, "", addSpace=False, orientation="vertical")


        crystal_box_2_1 = oasysgui.widgetBox(self.crystal_box_2, "", addSpace=False, orientation="horizontal")

        self.le_file_diffraction_profile = oasysgui.lineEdit(crystal_box_2_1, self,
                                                             "file_diffraction_profile", "File (user Diff Profile)",
                                                             tooltip="file_diffraction_profile",
                                                             labelWidth=120, valueType=str, orientation="horizontal")
        gui.button(crystal_box_2_1, self, "...", callback=self.select_file_diffraction_profile)

        oasysgui.lineEdit(self.crystal_box_2, self, "user_defined_bragg_angle",
                          "Bragg Angle respect to the surface [deg]", tooltip="user_defined_bragg_angle",
                          labelWidth=260, valueType=float,
                          orientation="horizontal", callback=self.crystal_diffraction_tab_visibility)
        oasysgui.lineEdit(self.crystal_box_2, self, "user_defined_asymmetry_angle", "Asymmetry angle [deg]",
                          tooltip="user_defined_asymmetry_angle",
                          labelWidth=260, valueType=float, orientation="horizontal",
                          callback=self.crystal_diffraction_tab_visibility)

        ##  parameters for internal calculations / xoppy file
        self.crystal_box_3 = oasysgui.widgetBox(crystal_box, "", addSpace=False, orientation="vertical") #, height=340)

        gui.comboBox(self.crystal_box_3, self, "user_defined_crystal", tooltip="user_defined_crystal",
                     label="Crystal", addSpace=True,
                     items=self.CRYSTALS, sendSelectedValue=False, orientation="horizontal", labelWidth=260)

        box_miller = oasysgui.widgetBox(self.crystal_box_3, "", orientation="horizontal", width=350)
        oasysgui.lineEdit(box_miller, self, "user_defined_h", tooltip="user_defined_h",
                          label="Miller Indices [h k l]", addSpace=True,
                          valueType=int, labelWidth=200, orientation="horizontal")
        oasysgui.lineEdit(box_miller, self, "user_defined_k", tooltip="user_defined_k",
                          addSpace=True, valueType=int, orientation="horizontal")
        oasysgui.lineEdit(box_miller, self, "user_defined_l", tooltip="user_defined_l",
                          addSpace=True, valueType=int, orientation="horizontal")


        ## autosetting
        self.crystal_box_4 = oasysgui.widgetBox(crystal_box, "", addSpace=False, orientation="vertical") #, height=240)

        gui.comboBox(self.crystal_box_4, self, "crystal_auto_setting", tooltip="crystal_auto_setting",
                     label="Auto setting", labelWidth=350, items=["No", "Yes"],
                     callback=self.crystal_diffraction_tab_visibility, sendSelectedValue=False, orientation="horizontal")

        gui.separator(self.crystal_box_4, height=10)

        ##
        self.autosetting_box = oasysgui.widgetBox(self.crystal_box_4, "", addSpace=False,
                                                  orientation="vertical")
        self.autosetting_box_empty = oasysgui.widgetBox(self.crystal_box_4, "", addSpace=False,
                                                        orientation="vertical")

        self.autosetting_box_units = oasysgui.widgetBox(self.autosetting_box, "", addSpace=False, orientation="vertical")

        gui.comboBox(self.autosetting_box_units, self, "units_in_use", tooltip="units_in_use", label="Units in use",
                     labelWidth=260, items=["eV", "Angstroms"],
                     callback=self.crystal_diffraction_tab_visibility, sendSelectedValue=False, orientation="horizontal")

        self.autosetting_box_units_1 = oasysgui.widgetBox(self.autosetting_box_units, "", addSpace=False,
                                                          orientation="vertical")

        oasysgui.lineEdit(self.autosetting_box_units_1, self, "photon_energy", "Set photon energy [eV]",
                          tooltip="photon_energy", labelWidth=260,
                          valueType=float, orientation="horizontal")

        self.autosetting_box_units_2 = oasysgui.widgetBox(self.autosetting_box_units, "", addSpace=False,
                                                          orientation="vertical")

        oasysgui.lineEdit(self.autosetting_box_units_2, self, "photon_wavelength", "Set wavelength [Å]",
                          tooltip="photon_wavelength", labelWidth=260,
                          valueType=float, orientation="horizontal")


        #
        # advanced_box = oasysgui.widgetBox(subtab_crystal_diffraction, "Advanced Settings", addSpace=True, orientation="vertical")

        # gui.comboBox(advanced_box, self, "method_efields_management", tooltip="method_efields_management",
        #              label="manage electric fields", labelWidth=160,
        #              items=["via Jones calculus (S4)",
        #                     "via rotations (S3)"],
        #              sendSelectedValue=False, orientation="horizontal",
        #              callback=self.crystal_diffraction_tab_visibility)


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
                    "DABAX_F0_FILE_INDEX", tooltip="DABAX_F0_FILE_INDEX",
                     items=dabax_f0_files(),
                     label="f0 file", addSpace=True, orientation="horizontal")
        gui.comboBox(self.dabax_box, self,
                    "DABAX_F1F2_FILE_INDEX", tooltip="DABAX_F1F2_FILE_INDEX",
                     items=dabax_f1f2_files(),
                     label="f1f2 file", addSpace=True, orientation="horizontal")

    def populate_tab_crystal_geometry(self, subtab_crystal_geometry):

        oasysgui.lineEdit(subtab_crystal_geometry, self,
                                                "thickness", "Crystal thickness [m]", tooltip="thickness",
                                                valueType=float, labelWidth=260, orientation="horizontal")
        oasysgui.lineEdit(subtab_crystal_geometry, self,
                                                "mosaicity_fwhm_deg", "Mosaicity FWHM [deg]", tooltip="mosaicity_fwhm_deg",
                                                valueType=float, labelWidth=260, orientation="horizontal")

        gui.comboBox(subtab_crystal_geometry, self, "mosaicity_profile_flag",
                                                 tooltip="mosaicity_profile_flag", label="Mosaicity profile",
                                                 labelWidth=355,
                                                 items=["Gaussian", "External (to be implemented)"],
                                                 sendSelectedValue=False,
                                                 orientation="horizontal")

        calculation_box = oasysgui.widgetBox(subtab_crystal_geometry, "Calculation", addSpace=True, orientation="vertical")

        gui.comboBox(calculation_box, self, "calculation_method", tooltip="calculation_method",
                     label="Calculation method", labelWidth=150,
                     items=["Macroscopic (1992 model)",
                            "Monte Carlo (crystallites)"],
                     sendSelectedValue=False, orientation="horizontal",
                     callback=self.set_calculation_method)

        self.mc_box = oasysgui.widgetBox(calculation_box, "", addSpace=False, orientation="vertical")

        gui.comboBox(self.mc_box, self, "mc_crystallite_thickness_flag", tooltip="mc_crystallite_thickness_flag",
                     label="Crystallite thickness", labelWidth=150,
                     items=["Automatic", "User-defined"],
                     sendSelectedValue=False, orientation="horizontal",
                     callback=self.set_calculation_method)

        self.mc_box_factor = oasysgui.widgetBox(self.mc_box, "", addSpace=False, orientation="vertical")
        oasysgui.lineEdit(self.mc_box_factor, self, "mc_crystallite_factor",
                          "Crystallite t0 / ampl-extinction-depth", tooltip="mc_crystallite_factor",
                          valueType=float, labelWidth=260, orientation="horizontal")

        self.mc_box_thickness = oasysgui.widgetBox(self.mc_box, "", addSpace=False, orientation="vertical")
        oasysgui.lineEdit(self.mc_box_thickness, self, "mc_crystallite_thickness",
                          "Crystallite thickness [m]", tooltip="mc_crystallite_thickness",
                          valueType=float, labelWidth=260, orientation="horizontal")

        # oasysgui.lineEdit(self.mc_box, self, "mc_max_energies",
        #                   "Max energies for crystallite curves", tooltip="mc_max_energies",
        #                   valueType=int, labelWidth=260, orientation="horizontal")


    #########################################################
    # Crystal Methods
    #########################################################

    def crystal_diffraction_tab_visibility(self):
        self.set_diffraction_calculation()
        self.set_autosetting()
        self.set_units_in_use()
        self.set_calculation_method()

    def set_calculation_method(self):
        self.mc_box.setVisible(self.calculation_method == 1)
        self.mc_box_factor.setVisible(self.mc_crystallite_thickness_flag == 0)
        self.mc_box_thickness.setVisible(self.mc_crystallite_thickness_flag == 1)

    def set_diffraction_calculation(self):
        self.crystal_box_1.setVisible(False)
        self.crystal_box_2.setVisible(False)
        self.crystal_box_3.setVisible(False)
        self.dabax_box.setVisible(False)

        if (self.diffraction_calculation == 0):   # internal xraylib
            self.crystal_box_3.setVisible(True)
        elif (self.diffraction_calculation == 1): # internal DABAX
            self.crystal_box_3.setVisible(True)
            self.dabax_box.setVisible(True)
        elif (self.diffraction_calculation == 2): # preprocessor bragg v1
            self.crystal_box_1.setVisible(True)
        elif (self.diffraction_calculation == 3): # preprocessor bragg v2
            self.crystal_box_1.setVisible(True)
        elif (self.diffraction_calculation == 4): # user file, E-independent
            self.crystal_box_2.setVisible(True)
        elif (self.diffraction_calculation == 5): # user file, E-dependent
            self.crystal_box_2.setVisible(True)

        if self.diffraction_calculation in (4,5):
            self.incidence_angle_deg_le.setEnabled(True)
            self.incidence_angle_rad_le.setEnabled(True)
            self.reflection_angle_deg_le.setEnabled(True)
            self.reflection_angle_rad_le.setEnabled(True)

    def select_file_crystal_parameters(self):
        self.le_file_crystal_parameters.setText(oasysgui.selectFileFromDialog(self, self.file_crystal_parameters, "Select File With Crystal Parameters"))

    def set_autosetting(self):
        self.autosetting_box_empty.setVisible(self.crystal_auto_setting == 0)
        self.autosetting_box.setVisible(self.crystal_auto_setting == 1)

        if self.crystal_auto_setting == 0:
            self.incidence_angle_deg_le.setEnabled(True)
            self.incidence_angle_rad_le.setEnabled(True)
            self.reflection_angle_deg_le.setEnabled(True)
            self.reflection_angle_rad_le.setEnabled(True)
        else:
            self.incidence_angle_deg_le.setEnabled(False)
            self.incidence_angle_rad_le.setEnabled(False)
            self.reflection_angle_deg_le.setEnabled(False)
            self.reflection_angle_rad_le.setEnabled(False)
            self.set_units_in_use()

    def set_units_in_use(self):
        self.autosetting_box_units_1.setVisible(self.units_in_use == 0)
        self.autosetting_box_units_2.setVisible(self.units_in_use == 1)

    def select_file_diffraction_profile(self):
        self.le_file_diffraction_profile.setText(oasysgui.selectFileFromDialog(self, self.file_diffraction_profile, "Select File With User Defined Diffraction Profile"))

    #########################################################
    # Preprocessors
    #########################################################

    @Inputs.bragg_preprocessor_data
    def setBraggProcessorData(self, data):
        if data is not None:
            if data.bragg_data_file != BraggPreProcessorData.NONE:
                self.file_crystal_parameters = data.bragg_data_file
                self.diffraction_calculation = 3
                self.crystal_diffraction_tab_visibility()
            else:
                QMessageBox.warning(self, "Warning", "Incompatible Preprocessor Data", QMessageBox.StandardButton.Ok)

    #########################################################
    # S4 objects
    #########################################################

    #########################################################
    # json loading (see gui/syned_json.py)
    #########################################################
    @classmethod
    def syned_classes(cls): return cls.surface_classes("MosaicCrystal", "mosaic_crystals")

    def populate_specific_from_syned(self, optical_element):
        arguments, notes = self.populate_surface_shape_from_syned(optical_element)
        get = arguments.get
        material = get("material", "")
        if material in self.CRYSTALS: self.user_defined_crystal = self.CRYSTALS.index(material)
        else: notes.append("crystal %s not in the widget list" % material)
        self.user_defined_h, self.user_defined_k, self.user_defined_l = get("miller_index_h"), get("miller_index_k"), get("miller_index_l")
        self.crystal_auto_setting = int(get("f_central", 0))
        self.units_in_use         = int(get("f_phot_cent", 0))
        if self.units_in_use == 0: self.photon_energy     = get("phot_cent", self.photon_energy)
        else:                      self.photon_wavelength = get("phot_cent", self.photon_wavelength)
        set_file_name(self, "file_crystal_parameters", get("file_refl"))
        self.diffraction_calculation = get("material_constants_library_flag", 0)
        for name in ("thickness", "mosaicity_fwhm_deg", "mosaicity_profile_flag", "calculation_method",
                     "mc_crystallite_thickness_flag", "mc_crystallite_factor", "mc_crystallite_thickness", "mc_max_energies"):
            if name in arguments: setattr(self, name, get(name))
        for key, files, setting in (("file_f0", dabax_f0_files(), "DABAX_F0_FILE_INDEX"),
                                    ("file_f1f2", dabax_f1f2_files(), "DABAX_F1F2_FILE_INDEX")):
            index = dabax_file_index(get("dabax"), key, files)
            if index is None: notes.append("dabax %s not in the widget list: default used" % key)
            else: setattr(self, setting, index)
        return notes

    def get_optical_element_instance(self):

        if self.surface_shape_type > 0 and self.surface_shape_parameters == 0:
            raise ValueError("Curved crystal with internal calculation not allowed.")

        try:    name = self.getNode().title
        except: name = "MosaicCrystal"

        if self.diffraction_calculation == 1:
            dabax = DabaxXraylib(file_f0="%s" % dabax_f0_files()[self.DABAX_F0_FILE_INDEX],
                                 file_f1f2="%s" % dabax_f1f2_files()[self.DABAX_F1F2_FILE_INDEX],
                                 )
        else:
            dabax = None

        if self.surface_shape_type == 0:
            crystal = S4PlaneMosaicCrystal(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                material=self.CRYSTALS[self.user_defined_crystal],
                miller_index_h=self.user_defined_h,  #todo: check if this is needed if material_constants_library_flag in (2,3)
                miller_index_k=self.user_defined_k,  #todo: check if this is needed if material_constants_library_flag in (2,3)
                miller_index_l=self.user_defined_l,  #todo: check if this is needed if material_constants_library_flag in (2,3)
                thickness=self.thickness,
                f_central=self.crystal_auto_setting,
                f_phot_cent=self.units_in_use,
                phot_cent=(self.photon_energy if (self.units_in_use == 0) else self.photon_wavelength),
                file_refl=self.file_crystal_parameters,
                material_constants_library_flag=self.diffraction_calculation,
                dabax=dabax,
                mosaicity_fwhm_deg=self.mosaicity_fwhm_deg,
                mosaicity_profile_flag=self.mosaicity_profile_flag,  # 0=Gaussian, 1=External
                calculation_method=self.calculation_method,  # 0=macroscopic (1992 model), 1=Monte Carlo
                mc_crystallite_thickness_flag=self.mc_crystallite_thickness_flag,  # 0=automatic, 1=user-defined
                mc_crystallite_factor=self.mc_crystallite_factor,
                mc_crystallite_thickness=self.mc_crystallite_thickness,
                mc_max_energies=self.mc_max_energies,
            )

        elif self.surface_shape_type == 1:
            print("FOCUSING DISTANCES: convexity:  ", numpy.logical_not(self.surface_curvature).astype(int))
            print("FOCUSING DISTANCES: radius:  ", self.spherical_radius)

            crystal = S4SphereMosaicCrystal(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                material=self.CRYSTALS[self.user_defined_crystal],
                miller_index_h=self.user_defined_h,
                miller_index_k=self.user_defined_k,
                miller_index_l=self.user_defined_l,
                thickness=self.thickness,
                f_central=self.crystal_auto_setting,
                f_phot_cent=self.units_in_use,
                phot_cent=(self.photon_energy if (self.units_in_use == 0) else self.photon_wavelength),
                file_refl=self.file_crystal_parameters,
                material_constants_library_flag=self.diffraction_calculation,
                radius=self.spherical_radius,
                is_cylinder=self.is_cylinder,
                cylinder_direction=self.cylinder_orientation, #  Direction:  TANGENTIAL = 0  SAGITTAL = 1
                convexity=numpy.logical_not(self.surface_curvature).astype(int), #  Convexity: NONE = -1  UPWARD = 0  DOWNWARD = 1
                dabax=dabax,
                mosaicity_fwhm_deg=self.mosaicity_fwhm_deg,
                mosaicity_profile_flag=self.mosaicity_profile_flag,  # 0=Gaussian, 1=External
                calculation_method=self.calculation_method,  # 0=macroscopic (1992 model), 1=Monte Carlo
                mc_crystallite_thickness_flag=self.mc_crystallite_thickness_flag,  # 0=automatic, 1=user-defined
                mc_crystallite_factor=self.mc_crystallite_factor,
                mc_crystallite_thickness=self.mc_crystallite_thickness,
                mc_max_energies=self.mc_max_energies,
            )
        elif self.surface_shape_type == 2:
            crystal = S4EllipsoidMosaicCrystal(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                material=self.CRYSTALS[self.user_defined_crystal],
                miller_index_h=self.user_defined_h,
                miller_index_k=self.user_defined_k,
                miller_index_l=self.user_defined_l,
                thickness=self.thickness,
                f_central=self.crystal_auto_setting,
                f_phot_cent=self.units_in_use,
                phot_cent=(self.photon_energy if (self.units_in_use == 0) else self.photon_wavelength),
                file_refl=self.file_crystal_parameters,
                material_constants_library_flag=self.diffraction_calculation,
                min_axis=self.ellipse_hyperbola_semi_minor_axis * 2, # todo: check factor 2
                maj_axis=self.ellipse_hyperbola_semi_major_axis * 2, # todo: check factor 2
                pole_to_focus=self.angle_of_majax_and_pole, # todo: change variable name,
                is_cylinder=self.is_cylinder,
                cylinder_direction=self.cylinder_orientation, #  Direction:  TANGENTIAL = 0  SAGITTAL = 1
                convexity=numpy.logical_not(self.surface_curvature).astype(int), #  Convexity: NONE = -1  UPWARD = 0  DOWNWARD = 1
                dabax=dabax,
                mosaicity_fwhm_deg=self.mosaicity_fwhm_deg,
                mosaicity_profile_flag=self.mosaicity_profile_flag,  # 0=Gaussian, 1=External
                calculation_method=self.calculation_method,  # 0=macroscopic (1992 model), 1=Monte Carlo
                mc_crystallite_thickness_flag=self.mc_crystallite_thickness_flag,  # 0=automatic, 1=user-defined
                mc_crystallite_factor=self.mc_crystallite_factor,
                mc_crystallite_thickness=self.mc_crystallite_thickness,
                mc_max_energies=self.mc_max_energies,
            )
        elif self.surface_shape_type == 3:
            crystal = S4HyperboloidMosaicCrystal(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                material=self.CRYSTALS[self.user_defined_crystal],
                miller_index_h=self.user_defined_h,
                miller_index_k=self.user_defined_k,
                miller_index_l=self.user_defined_l,
                thickness=self.thickness,
                f_central=self.crystal_auto_setting,
                f_phot_cent=self.units_in_use,
                phot_cent=(self.photon_energy if (self.units_in_use == 0) else self.photon_wavelength),
                file_refl=self.file_crystal_parameters,
                material_constants_library_flag=self.diffraction_calculation,
                min_axis=self.ellipse_hyperbola_semi_minor_axis * 2, # todo: check factor 2
                maj_axis=self.ellipse_hyperbola_semi_major_axis * 2, # todo: check factor 2
                pole_to_focus=self.angle_of_majax_and_pole, # todo: change variable name
                is_cylinder=self.is_cylinder,
                cylinder_direction=self.cylinder_orientation, #  Direction:  TANGENTIAL = 0  SAGITTAL = 1
                convexity=numpy.logical_not(self.surface_curvature).astype(int), #  Convexity: NONE = -1  UPWARD = 0  DOWNWARD = 1
                dabax=dabax,
                mosaicity_fwhm_deg=self.mosaicity_fwhm_deg,
                mosaicity_profile_flag=self.mosaicity_profile_flag,  # 0=Gaussian, 1=External
                calculation_method=self.calculation_method,  # 0=macroscopic (1992 model), 1=Monte Carlo
                mc_crystallite_thickness_flag=self.mc_crystallite_thickness_flag,  # 0=automatic, 1=user-defined
                mc_crystallite_factor=self.mc_crystallite_factor,
                mc_crystallite_thickness=self.mc_crystallite_thickness,
                mc_max_energies=self.mc_max_energies,
            )
        elif self.surface_shape_type == 4:
            crystal = S4ParaboloidMosaicCrystal(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                material=self.CRYSTALS[self.user_defined_crystal],
                miller_index_h=self.user_defined_h,
                miller_index_k=self.user_defined_k,
                miller_index_l=self.user_defined_l,
                thickness=self.thickness,
                f_central=self.crystal_auto_setting,
                f_phot_cent=self.units_in_use,
                phot_cent=(self.photon_energy if (self.units_in_use == 0) else self.photon_wavelength),
                file_refl=self.file_crystal_parameters,
                material_constants_library_flag=self.diffraction_calculation,
                at_infinity=self.focus_location,  # Side:  Side.SOURCE: SOURCE = 0  IMAGE = 1
                parabola_parameter=self.paraboloid_parameter,
                pole_to_focus=self.angle_of_majax_and_pole,
                is_cylinder=self.is_cylinder,
                cylinder_direction=self.cylinder_orientation, #  Direction:  TANGENTIAL = 0  SAGITTAL = 1
                convexity=numpy.logical_not(self.surface_curvature).astype(int), #  Convexity: NONE = -1  UPWARD = 0  DOWNWARD = 1
                dabax=dabax,
                mosaicity_fwhm_deg=self.mosaicity_fwhm_deg,
                mosaicity_profile_flag=self.mosaicity_profile_flag,  # 0=Gaussian, 1=External
                calculation_method=self.calculation_method,  # 0=macroscopic (1992 model), 1=Monte Carlo
                mc_crystallite_thickness_flag=self.mc_crystallite_thickness_flag,  # 0=automatic, 1=user-defined
                mc_crystallite_factor=self.mc_crystallite_factor,
                mc_crystallite_thickness=self.mc_crystallite_thickness,
                mc_max_energies=self.mc_max_energies,
            )
        elif self.surface_shape_type == 5:
            crystal = S4ToroidMosaicCrystal(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                material=self.CRYSTALS[self.user_defined_crystal],
                miller_index_h=self.user_defined_h,
                miller_index_k=self.user_defined_k,
                miller_index_l=self.user_defined_l,
                thickness=self.thickness,
                f_central=self.crystal_auto_setting,
                f_phot_cent=self.units_in_use,
                phot_cent=(self.photon_energy if (self.units_in_use == 0) else self.photon_wavelength),
                file_refl=self.file_crystal_parameters,
                material_constants_library_flag=self.diffraction_calculation,
                min_radius=self.torus_minor_radius,
                maj_radius=self.torus_major_radius,
                f_torus=self.toroidal_mirror_pole_location,
                dabax=dabax,
                mosaicity_fwhm_deg=self.mosaicity_fwhm_deg,
                mosaicity_profile_flag=self.mosaicity_profile_flag,  # 0=Gaussian, 1=External
                calculation_method=self.calculation_method,  # 0=macroscopic (1992 model), 1=Monte Carlo
                mc_crystallite_thickness_flag=self.mc_crystallite_thickness_flag,  # 0=automatic, 1=user-defined
                mc_crystallite_factor=self.mc_crystallite_factor,
                mc_crystallite_thickness=self.mc_crystallite_thickness,
                mc_max_energies=self.mc_max_energies,
            )
        elif self.surface_shape_type == 6:
            crystal = S4ConicMosaicCrystal(
                name=name,
                boundary_shape=self.get_boundary_shape(),
                material=self.CRYSTALS[self.user_defined_crystal],
                miller_index_h=self.user_defined_h,
                miller_index_k=self.user_defined_k,
                miller_index_l=self.user_defined_l,
                thickness=self.thickness,
                f_central=self.crystal_auto_setting,
                f_phot_cent=self.units_in_use,
                phot_cent=(self.photon_energy if (self.units_in_use == 0) else self.photon_wavelength),
                file_refl=self.file_crystal_parameters,
                material_constants_library_flag=self.diffraction_calculation,
                conic_coefficients=[
                     self.conic_coefficient_0,self.conic_coefficient_1,self.conic_coefficient_2,
                     self.conic_coefficient_3,self.conic_coefficient_4,self.conic_coefficient_5,
                     self.conic_coefficient_6,self.conic_coefficient_7,self.conic_coefficient_8,
                     self.conic_coefficient_9],
                dabax=dabax,
                mosaicity_fwhm_deg=self.mosaicity_fwhm_deg,
                mosaicity_profile_flag=self.mosaicity_profile_flag,  # 0=Gaussian, 1=External
                calculation_method=self.calculation_method,  # 0=macroscopic (1992 model), 1=Monte Carlo
                mc_crystallite_thickness_flag=self.mc_crystallite_thickness_flag,  # 0=automatic, 1=user-defined
                mc_crystallite_factor=self.mc_crystallite_factor,
                mc_crystallite_thickness=self.mc_crystallite_thickness,
                mc_max_energies=self.mc_max_energies,
            )

        # if error is selected...

        if self.modified_surface:
            return S4AdditionalNumericalMeshMosaicCrystal(name=name,
                        ideal_crystal=crystal,
                        numerical_mesh_crystal=S4NumericalMeshMosaicCrystal(
                            surface_data_file=self.ms_defect_file_name,
                            boundary_shape=None,
                            material=self.CRYSTALS[self.user_defined_crystal],
                            miller_index_h=self.user_defined_h,
                            miller_index_k=self.user_defined_k,
                            miller_index_l=self.user_defined_l,
                            thickness=self.thickness,
                            f_central=self.crystal_auto_setting,
                            f_phot_cent=self.units_in_use,
                            phot_cent=(self.photon_energy if (
                            self.units_in_use == 0) else self.photon_wavelength),
                            file_refl=self.file_crystal_parameters,
                            material_constants_library_flag=self.diffraction_calculation,
                            dabax=dabax,
                            mosaicity_fwhm_deg=self.mosaicity_fwhm_deg,
                            mosaicity_profile_flag=self.mosaicity_profile_flag,  # 0=Gaussian, 1=External (to be implemented)
                            calculation_method=self.calculation_method,  # 0=macroscopic (1992 model), 1=Monte Carlo
                            mc_crystallite_thickness_flag=self.mc_crystallite_thickness_flag,  # 0=automatic, 1=user-defined
                            mc_crystallite_factor=self.mc_crystallite_factor,
                            mc_crystallite_thickness=self.mc_crystallite_thickness,
                            mc_max_energies=self.mc_max_energies,
                            )
                        )
        else:
            return crystal

    def get_beamline_element_instance(self):

        if self.modified_surface:
            return S4AdditionalNumericalMeshMosaicCrystalElement()
        else:
            if self.surface_shape_type == 0:   return       S4PlaneMosaicCrystalElement()
            elif self.surface_shape_type == 1: return      S4SphereMosaicCrystalElement()
            elif self.surface_shape_type == 2: return   S4EllipsoidMosaicCrystalElement()
            elif self.surface_shape_type == 3: return S4HyperboloidMosaicCrystalElement()
            elif self.surface_shape_type == 4: return  S4ParaboloidMosaicCrystalElement()
            elif self.surface_shape_type == 5: return      S4ToroidMosaicCrystalElement()
            elif self.surface_shape_type == 6: return       S4ConicMosaicCrystalElement()

    def _post_trace_operations(self, output_beam, footprint, element, beamline):
        angle_radial, angle_radial_out, _ = element.get_coordinates().get_angles()

        self.incidence_angle_deg   = numpy.round(numpy.degrees(angle_radial),5)
        self.reflection_angle_deg  = numpy.round(numpy.degrees(angle_radial_out),5)
        self.incidence_angle_mrad  = numpy.round(1e3 * (numpy.pi / 2 - angle_radial),5)
        self.reflection_angle_mrad = numpy.round(1e3 * (numpy.pi / 2 - angle_radial_out),5)

class OWMosaicCrystal(_OWMosaicCrystal):
    name = "Mosaic Crystal"
    description = "Shadow Mosaic Crystal"
    icon = "icons/plane_mosaic_crystal.png"

    priority = 1.31

    def get_oe_type(self):
        return "mosaic_crystal", "MosaicCrystal"


add_widget_parameters_to_module(__name__)

if __name__ == "__main__":
    import sys
    from shadow4.beamline.s4_beamline import S4Beamline
    from shadow4.sources.source_geometrical.source_geometrical import SourceGeometrical
    def get_test_beam():
        from shadow4.sources.source_geometrical.source_geometrical import SourceGeometrical
        light_source = SourceGeometrical(name='SourceGeometrical', nrays=5000, seed=5676561)
        light_source.set_spatial_type_point()
        light_source.set_angular_distribution_flat(hdiv1=-0.000000, hdiv2=0.000000, vdiv1=-0.000000, vdiv2=0.000000)
        light_source.set_energy_distribution_uniform(value_min=7990.000000, value_max=8010.000000, unit='eV')
        light_source.set_polarization(polarization_degree=1.000000, phase_diff=0.000000, coherent_beam=0)
        beam = light_source.get_beam()
        from orangecontrib.shadow4.util.shadow4_objects import ShadowData
        return ShadowData(beam=beam, beamline=S4Beamline(light_source=light_source))

    from AnyQt.QtWidgets import QApplication
    a = QApplication(sys.argv)
    ow = OWMosaicCrystal()
    ow.set_shadow_data(get_test_beam())
    ow.show()
    a.exec()
    ow.saveSettings()
