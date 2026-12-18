// Simcenter STAR-CCM+ Java Macro: Step 02 - Polyhedral + 16 Prism Layers (y+ < 1)
// Matches OpenFOAM 14 wall-resolved target: dy1 = 18 um, total BL = 1.57 mm, bend refinement = 1.0 mm
// Usage: starccm+ -batch Step02_Mesh_Polyhedral.java -np 12 pipeBend_01_geom.sim
package macro;

import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Locale;

import star.common.*;
import star.base.neo.*;
import star.meshing.*;
import star.resurfacer.*;
import star.dualmesher.*;
import star.prismmesher.*;

public class Step02_Mesh_Polyhedral extends StarMacro {

    private static final String DEFAULT_WORK_DIR = "C:\\Users\\Admin\\Desktop\\90-pipe-star";

    @Override
    public void execute() {
        Simulation sim = getActiveSimulation();
        long t0 = System.nanoTime();

        Units meters = (Units) sim.getUnitsManager().getObject("m");
        GeometryPart pipePart = sim.get(SimulationPartManager.class).getPart("pipeBend");
        GeometryPart bendBox = sim.get(SimulationPartManager.class).getPart("bendBox");

        AutoMeshOperation autoMeshOp = sim.get(MeshOperationManager.class).createAutoMeshOperation(
            new StringVector(new String[]{
                "star.resurfacer.ResurfacerAutoMesher",
                "star.dualmesher.DualAutoMesher",
                "star.prismmesher.PrismAutoMesher"
            }),
            new NeoObjectVector(new Object[]{pipePart})
        );
        autoMeshOp.setPresentationName("Automated Mesh Polyhedral");

        // Base size = 2.0 mm; surface size 50%-100% (1.0 - 2.0 mm)
        autoMeshOp.getDefaultValues().get(BaseSize.class).setValue(0.0020);
        autoMeshOp.getDefaultValues().get(BaseSize.class).setUnits(meters);

        PartsTargetSurfaceSize targetSurf = autoMeshOp.getDefaultValues().get(PartsTargetSurfaceSize.class);
        targetSurf.getRelativeSizeScalar().setValue(100.0);

        PartsMinimumSurfaceSize minSurf = autoMeshOp.getDefaultValues().get(PartsMinimumSurfaceSize.class);
        minSurf.getRelativeSizeScalar().setValue(25.0);

        // 16 wall-resolved prism layers: dy1 = 18 um, total thickness = 1.57 mm (matches OpenFOAM)
        PrismAutoMesher prismMesher = (PrismAutoMesher) autoMeshOp.getMeshers().getObject("Prism Layer Mesher");
        prismMesher.getPrismStretchingOption().setSelected(PrismStretchingOption.Type.WALL_THICKNESS);
        prismMesher.setMinimumThickness(0.05);
        prismMesher.setGapFillPercentage(25.0);

        autoMeshOp.getDefaultValues().get(NumPrismLayers.class).getNumLayersValue().getQuantity().setValue(16.0);

        PrismThickness prismThick = autoMeshOp.getDefaultValues().get(PrismThickness.class);
        prismThick.getRelativeOrAbsoluteOption().setSelected(RelativeOrAbsoluteOption.Type.ABSOLUTE);
        prismThick.getAbsoluteSizeValue().setValue(0.00157);
        prismThick.getAbsoluteSizeValue().setUnits(meters);

        PrismWallThickness wallThick = autoMeshOp.getDefaultValues().get(PrismWallThickness.class);
        wallThick.setValue(1.8e-5);
        wallThick.setUnits(meters);

        // Volumetric refinement inside bendBox (50% of 2.0 mm = 1.0 mm inside the 90-deg bend)
        VolumeCustomMeshControl volCtrl = autoMeshOp.getCustomMeshControls().createVolumeControl();
        volCtrl.setPresentationName("Bend_1mm_Refinement");
        volCtrl.getGeometryObjects().setObjects(bendBox);
        volCtrl.getCustomConditions().get(VolumeControlResurfacerSizeOption.class).setVolumeControlBaseSizeOption(true);
        volCtrl.getCustomConditions().get(VolumeControlDualMesherSizeOption.class).setVolumeControlBaseSizeOption(true);
        VolumeControlSize volSize = volCtrl.getCustomValues().get(VolumeControlSize.class);
        volSize.getRelativeOrAbsoluteOption().setSelected(RelativeOrAbsoluteOption.Type.RELATIVE);
        volSize.getRelativeSizeScalar().setValue(50.0);

        // Disable prism layers on inlet and outlet flow boundaries
        SurfaceCustomMeshControl ioCtrl = autoMeshOp.getCustomMeshControls().createSurfaceControl();
        ioCtrl.setPresentationName("Disable_Prism_Inlet_Outlet");
        ArrayList<PartSurface> ioSurfs = new ArrayList<>();
        for (PartSurface ps : pipePart.getPartSurfaces()) {
            String n = ps.getPresentationName().toLowerCase(Locale.ROOT);
            if (n.contains("inlet") || n.contains("outlet")) {
                ioSurfs.add(ps);
            }
        }
        ioCtrl.getGeometryObjects().setObjects(ioSurfs);
        ioCtrl.getCustomConditions().get(PartsCustomizePrismMesh.class).getCustomPrismOptions().setSelected(
            PartsCustomPrismsOption.Type.DISABLE
        );

        // Generate volume mesh
        autoMeshOp.execute();

        FvRepresentation fvRep = (FvRepresentation) sim.getRepresentationManager().getObject("Volume Mesh");
        long cellCount = fvRep.getCellCount();

        double elapsedSec = (System.nanoTime() - t0) / 1.0e9;
        File workDir = resolveWorkDir(sim);
        appendTiming(new File(workDir, "starccm_timings.csv"), "step02_polyhedral_mesh_sec", elapsedSec, cellCount);

        File outSim = new File(workDir, "pipeBend_02_poly_mesh.sim");
        sim.saveState(outSim.getAbsolutePath());
        sim.println(String.format(Locale.US, "Step02_Mesh_Polyhedral complete: %d cells in %.3f s -> %s",
            cellCount, elapsedSec, outSim.getAbsolutePath()));
    }

    private File resolveWorkDir(Simulation sim) {
        File winDir = new File(DEFAULT_WORK_DIR);
        if (winDir.exists()) return winDir;
        String sdir = sim.getSessionDir();
        if (sdir != null && !sdir.isEmpty()) {
            File f = new File(sdir);
            if (f.exists()) return f;
        }
        return new File(".").getAbsoluteFile();
    }

    private void appendTiming(File csvFile, String stage, double wallSec, long cells) {
        boolean writeHeader = !csvFile.exists();
        try (PrintWriter pw = new PrintWriter(new FileWriter(csvFile, true))) {
            if (writeHeader) {
                pw.println("stage,wall_sec,cell_count");
            }
            pw.printf(Locale.US, "%s,%.3f,%d%n", stage, wallSec, cells);
        } catch (Exception e) {
            getActiveSimulation().println("Warning: could not write timing CSV: " + e.getMessage());
        }
    }
}
