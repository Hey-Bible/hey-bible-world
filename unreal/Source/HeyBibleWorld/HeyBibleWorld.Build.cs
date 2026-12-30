using UnrealBuildTool;

public class HeyBibleWorld : ModuleRules
{
	public HeyBibleWorld(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "AudioMixer", "GeometryCache", "InputCore", "Json", "MoviePlayer", "Slate", "SlateCore" });
	}
}
